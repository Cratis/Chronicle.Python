# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""The Chronicle client."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable, Mapping
from types import TracebackType

from .artifacts import Artifacts
from .connection import ChronicleConnection
from .connection_string import ChronicleConnectionOptions, parse_connection_string
from .errors import ChronicleConnectionError
from .event_store import DEFAULT_NAMESPACE, EventStore
from .external_services import ExternalServiceBuilder

__all__ = ["ChronicleClient"]


class ChronicleClient:
    """The entry point to Chronicle: one connection to a kernel, and the event stores used through it.

    Use it as an async context manager::

        async with ChronicleClient("chronicle://localhost:35000") as client:
            store = await client.get_event_store("library")
            await store.event_log.append(book_id, BookAdded(title="Dune"))

    By default every event type, reactor, reducer, projection and constraint decorated in an imported module is
    registered when an event store is first used. Pass ``artifacts`` to choose them yourself, for example
    ``Artifacts.discover("library")`` to import a package first.

    Pass ``skip_compatibility_check=True`` to connect without checking the kernel's wire contracts.

    Pass ``propose_declared_defaults=True`` to send the defaults declared on event dataclasses when registering them.
    The kernel records the default of a field added to a registered generation, and refuses a different one later.

    Pass ``external_services`` (service name to the function that configures it, as for
    :meth:`~cratis_chronicle.ExternalServices.register`) to register external services in every event store before its
    artifacts. A read model stored in an external service needs its service registered first.
    """

    def __init__(
        self,
        connection: str | ChronicleConnectionOptions = "chronicle://localhost:35000",
        *,
        artifacts: Artifacts | None = None,
        root_certificates: bytes | None = None,
        registrant: str | None = None,
        connect_timeout: float = 30.0,
        skip_compatibility_check: bool = False,
        propose_declared_defaults: bool = False,
        external_services: Mapping[str, Callable[[ExternalServiceBuilder], object]] | None = None,
    ) -> None:
        options = parse_connection_string(connection) if isinstance(connection, str) else connection
        self._connection = ChronicleConnection(
            options, root_certificates=root_certificates, skip_compatibility_check=skip_compatibility_check
        )
        self._artifacts = artifacts
        self._registrant = registrant if registrant is not None else _program_name()
        self._connect_timeout = connect_timeout
        self._propose_declared_defaults = propose_declared_defaults
        self._external_services = dict(external_services or {})
        self._event_stores: dict[tuple[str, str], EventStore] = {}
        self._branch_names: dict[tuple[str, str], str] = {}
        self._lock = asyncio.Lock()
        self._connected = False

    @property
    def options(self) -> ChronicleConnectionOptions:
        """The options the client connects with. The client secret is redacted from their ``repr``."""
        return self._connection.options

    async def connect(self) -> None:
        """Connect to the kernel. Called by ``async with``; calling it again does nothing."""
        if not self._connected:
            await self._connection.open(timeout=self._connect_timeout)
            self._connected = True

    async def close(self) -> None:
        """Stop reactors, reducers, and read model streams, then close the connection."""
        for store in self._event_stores.values():
            await store.stop()
        self._event_stores.clear()
        await self._connection.close()
        self._connected = False

    async def __aenter__(self) -> ChronicleClient:
        await self.connect()
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: TracebackType | None
    ) -> None:
        await self.close()

    async def get_event_store(self, name: str, namespace: str = DEFAULT_NAMESPACE) -> EventStore:
        """The event store ``name`` in ``namespace``, created on the kernel if needed, with the artifacts registered."""
        if not self._connected:
            raise ChronicleConnectionError(
                "Connect the client first, for example with 'async with ChronicleClient(...)'"
            )
        key = (name, namespace)
        async with self._lock:
            store = self._event_stores.get(key)
            if store is None:
                store = EventStore(
                    self._connection,
                    name,
                    namespace,
                    registrant=self._registrant,
                    open_scope=lambda scoped, branch: self._open_scope(name, scoped, branch),
                    branch=self._branch_names.get(key),
                    propose_declared_defaults=self._propose_declared_defaults,
                )
                await store.ensure()
                # A read model stored in an external service is refused unless the service exists, so they go first.
                for service, configure in self._external_services.items():
                    await store.external_services.register(service, configure)
                await store.register(self._artifacts if self._artifacts is not None else Artifacts.discover())
                self._event_stores[key] = store
            return store

    async def _open_scope(self, name: str, namespace: str, branch: str | None) -> EventStore:
        # The event store of a rehearsal or branch is the event store of the namespace the kernel addresses it as.
        if branch is not None:
            self._branch_names.setdefault((name, namespace), branch)
        return await self.get_event_store(name, namespace)


def _program_name() -> str:
    main = sys.modules.get("__main__")
    path = getattr(main, "__file__", None) or sys.argv[0] if sys.argv else ""
    return str(path).rsplit("/", 1)[-1] or "python"
