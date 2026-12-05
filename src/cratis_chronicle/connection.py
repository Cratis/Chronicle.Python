# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""The gRPC channel to the kernel and the session that keeps the client counted as connected."""

from __future__ import annotations

import asyncio
import logging
import os
import platform
import random
import ssl
import sys
import time
import uuid
from collections.abc import Callable
from typing import Any, TypeVar, cast

import grpc
from cratis_chronicle_contracts import clients_pb2, clients_pb2_grpc

from ._compatibility import check_compatibility
from .auth import BearerTokenPlugin
from .connection_string import ChronicleConnectionOptions
from .errors import ChronicleConnectionError, InsecureTransportError
from .http_transport import StreamFormTransport
from .tls import resolve_tls_trust
from .token_provider import OAuthTokenProvider

__all__ = ["ChronicleConnection", "ConnectionLifecycle"]

_LOGGER = logging.getLogger("cratis_chronicle")
_MAX_MESSAGE_SIZE = 100 * 1024 * 1024
_KEEP_ALIVE_TIMEOUT_SECONDS = 5.0
_HEALTHY_SESSION_SECONDS = 30.0
_MAX_BACKOFF_SECONDS = 30.0
CLIENT_TYPE = "Python"

S = TypeVar("S")


class ConnectionLifecycle:
    """Tracks whether the client has a session with the kernel, and under which connection id.

    The kernel keys every reactor and reducer subscription by connection id and drops them when the session is lost,
    so observers wait here for a connection and re-register whenever the id changes.
    """

    def __init__(self) -> None:
        self._connection_id: str | None = None
        self._changed = asyncio.Event()
        self._reconnect_requests: set[str] = set()
        self._failure: BaseException | None = None

    @property
    def connection_id(self) -> str | None:
        """The id of the current session, or ``None`` while disconnected."""
        return self._connection_id

    def _notify(self) -> None:
        self._changed.set()
        self._changed = asyncio.Event()

    def mark_connected(self, connection_id: str) -> None:
        if self._connection_id != connection_id:
            self._connection_id = connection_id
            self._notify()

    def mark_disconnected(self) -> None:
        if self._connection_id is not None:
            self._connection_id = None
            self._notify()

    def mark_failed(self, error: BaseException) -> None:
        self._failure = error
        self._notify()

    def request_reconnect(self, connection_id: str) -> None:
        """Ask for a new session because the kernel no longer knows ``connection_id``."""
        self._reconnect_requests.add(connection_id)
        self._notify()

    def is_reconnect_requested(self, connection_id: str) -> bool:
        return connection_id in self._reconnect_requests

    async def wait_connected(self) -> str:
        """Wait until there is a session, and return its connection id."""
        while self._connection_id is None:
            if self._failure is not None:
                raise self._failure
            await self._changed.wait()
        return self._connection_id

    async def wait_changed_from(self, connection_id: str) -> None:
        """Wait until the session ``connection_id`` is gone or replaced."""
        while self._connection_id == connection_id and connection_id not in self._reconnect_requests:
            await self._changed.wait()


class ChronicleConnection:
    """Owns the channel to one kernel, its credentials and the keep-alive session.

    Create it through :class:`cratis_chronicle.ChronicleClient`; it is opened by :meth:`open` and released by
    :meth:`close`.
    """

    def __init__(
        self,
        options: ChronicleConnectionOptions,
        *,
        root_certificates: bytes | None = None,
        keep_alive: bool = True,
        skip_compatibility_check: bool = False,
    ) -> None:
        self.options = options
        self._root_certificates = root_certificates
        self._keep_alive = keep_alive
        self._skip_compatibility_check = skip_compatibility_check
        self.capabilities: frozenset[str] | None = None
        self._channel: grpc.aio.Channel | None = None
        self._stubs: dict[Callable[[grpc.aio.Channel], Any], Any] = {}
        self.lifecycle = ConnectionLifecycle()
        self.token_provider: OAuthTokenProvider | None = None
        self._session: asyncio.Task[None] | None = None

    @property
    def channel(self) -> grpc.aio.Channel:
        if self._channel is None:
            raise ChronicleConnectionError("The connection is not open")
        return self._channel

    def stub(self, stub_type: Callable[[grpc.aio.Channel], S]) -> S:
        """A generated gRPC stub bound to this connection's channel."""
        if stub_type not in self._stubs:
            self._stubs[stub_type] = stub_type(self.channel)
        return cast(S, self._stubs[stub_type])

    async def open(self, *, timeout: float = 30.0) -> None:
        """Dial the kernel, verify credentials and compatibility, and establish the keep-alive session."""
        options = self.options
        if not options.tls:
            raise InsecureTransportError(
                "The Python client connects over TLS only; it never sends credentials over an unencrypted connection"
            )
        # skipTlsValidation trusts the certificate a *local* kernel presents (gRPC cannot turn validation off). A remote
        # kernel's certificate must always chain to a trusted root.
        trust = await resolve_tls_trust(
            options, ca_certificates=self._root_certificates, fetch_certificate=self._fetch_server_certificate
        )
        assert trust is not None  # options.tls is checked above
        root_certificates = trust.root_certificates

        self.token_provider = OAuthTokenProvider(options, StreamFormTransport(trust.ssl_context()))
        await self.token_provider.get_token()

        credentials = grpc.composite_channel_credentials(
            grpc.ssl_channel_credentials(root_certificates=root_certificates),
            grpc.metadata_call_credentials(BearerTokenPlugin(self.token_provider, asyncio.get_running_loop())),
        )
        self._channel = grpc.aio.secure_channel(
            self._authority(),
            credentials,
            options=[
                ("grpc.max_receive_message_length", _MAX_MESSAGE_SIZE),
                ("grpc.max_send_message_length", _MAX_MESSAGE_SIZE),
            ],
        )

        try:
            session_timeout = await self._preflight(timeout)
            if not self._keep_alive:
                self.lifecycle.mark_connected(str(uuid.uuid4()))
                return
            self._session = asyncio.create_task(self._run_sessions(), name="chronicle-keep-alive")
            await asyncio.wait_for(self.lifecycle.wait_connected(), session_timeout)
        except asyncio.TimeoutError:
            await self.close()
            raise ChronicleConnectionError(
                f"No session with the kernel at {self._authority()} within {timeout}s"
            ) from None
        except BaseException:
            await self.close()
            raise

    async def _preflight(self, timeout: float) -> float:
        if self._skip_compatibility_check:
            return timeout
        started = time.monotonic()
        try:
            self.capabilities = await asyncio.wait_for(
                check_compatibility(
                    self.stub(clients_pb2_grpc.ConnectionServiceStub),
                    endpoint=self._authority(),
                    client_type=CLIENT_TYPE,
                    client_version=_client_version(),
                ),
                timeout,
            )
        except asyncio.TimeoutError:
            raise ChronicleConnectionError(
                f"Compatibility check with the kernel at {self._authority()} timed out within {timeout}s"
            ) from None
        return timeout - (time.monotonic() - started)

    async def close(self) -> None:
        """Stop the keep-alive session and close the channel."""
        if self._session is not None:
            self._session.cancel()
            try:
                await self._session
            except (asyncio.CancelledError, Exception):  # noqa: S110 - shutting down
                pass
            self._session = None
        self.lifecycle.mark_disconnected()
        self.capabilities = None
        if self.token_provider is not None:
            await self.token_provider.aclose()
            self.token_provider = None
        if self._channel is not None:
            await self._channel.close()
            self._channel = None
            self._stubs.clear()

    def _authority(self) -> str:
        host = f"[{self.options.host}]" if ":" in self.options.host else self.options.host
        return f"{host}:{self.options.port}"

    def _fetch_server_certificate(self, host: str, port: int) -> str:
        try:
            return ssl.get_server_certificate((host, port), timeout=10)
        except OSError as error:
            message = f"Could not reach the kernel at {self._authority()} ({type(error).__name__})"
        raise ChronicleConnectionError(message)

    async def _run_sessions(self) -> None:
        stub = self.stub(clients_pb2_grpc.ConnectionServiceStub)
        attempt = 0
        while True:
            connection_id = str(uuid.uuid4())
            started = time.monotonic()
            try:
                await self._run_session(stub, connection_id)
            except asyncio.CancelledError:
                raise
            except grpc.aio.AioRpcError as error:
                if error.code() in (grpc.StatusCode.UNAUTHENTICATED, grpc.StatusCode.PERMISSION_DENIED):
                    self.lifecycle.mark_failed(
                        ChronicleConnectionError(f"The kernel refused the client ({error.code().name})")
                    )
                _LOGGER.warning("Chronicle session %s ended: %s", connection_id, error.code().name)
            except Exception as error:  # noqa: BLE001 - a session failure is retried
                _LOGGER.warning("Chronicle session %s ended: %s", connection_id, type(error).__name__)
            self.lifecycle.mark_disconnected()
            attempt = 1 if time.monotonic() - started > _HEALTHY_SESSION_SECONDS else attempt + 1
            ceiling = min(2 ** (attempt - 1), _MAX_BACKOFF_SECONDS)
            await asyncio.sleep(ceiling / 2 + random.uniform(0, ceiling / 2))  # noqa: S311 - jitter, not security

    async def _run_session(self, stub: clients_pb2_grpc.ConnectionServiceStub, connection_id: str) -> None:
        """Run one session: the kernel streams a keep-alive each second, and each one is answered."""
        request = clients_pb2.ConnectRequest(
            ConnectionId=connection_id,
            ClientVersion=_client_version(),
            IsRunningWithDebugger=sys.gettrace() is not None,
            ProcessId=os.getpid(),
            ProcessPath=sys.executable,
            MachineName=platform.node(),
            ClientType=CLIENT_TYPE,
        )
        call = stub.Connect(request)
        iterator = call.__aiter__()
        try:
            while not self.lifecycle.is_reconnect_requested(connection_id):
                try:
                    await asyncio.wait_for(iterator.__anext__(), _KEEP_ALIVE_TIMEOUT_SECONDS)
                except StopAsyncIteration:
                    return
                except asyncio.TimeoutError:
                    _LOGGER.warning(
                        "No keep-alive from the kernel within %ss; reconnecting", _KEEP_ALIVE_TIMEOUT_SECONDS
                    )
                    return
                await stub.ConnectionKeepAlive(clients_pb2.ConnectionKeepAlive(ConnectionId=connection_id))
                self.lifecycle.mark_connected(connection_id)
        finally:
            call.cancel()


def _client_version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("cratis-chronicle")
    except PackageNotFoundError:
        return "0.0.0"
