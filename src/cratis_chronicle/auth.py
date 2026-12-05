# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""OAuth client-credentials tokens for the kernel, and their propagation onto gRPC calls."""

from __future__ import annotations

import json
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

import grpc

from .errors import ChronicleConnectionError

__all__ = ["AccessToken", "BearerTokenPlugin", "TokenProvider"]

_REFRESH_MARGIN_SECONDS = 30.0
_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class AccessToken:
    """An access token and the monotonic time it expires at."""

    value: str
    expires_at: float

    def __repr__(self) -> str:
        return f"AccessToken(value='****', expires_at={self.expires_at})"


Fetch = Callable[[], AccessToken]


class TokenProvider:
    """Obtains, caches and refreshes the access token for one kernel.

    The token is refreshed shortly before it expires, and :meth:`invalidate` forces the next call to fetch a new one,
    for example after the kernel answered ``UNAUTHENTICATED``. Safe to use from several threads, which is what gRPC
    does when it asks for call metadata.
    """

    def __init__(
        self,
        token_endpoint: str,
        client_id: str,
        client_secret: str,
        ssl_context: ssl.SSLContext | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        fetch: Fetch | None = None,
    ) -> None:
        self._endpoint = token_endpoint
        self._client_id = client_id
        self._client_secret = client_secret
        self._ssl_context = ssl_context
        self._clock = clock
        self._fetch = fetch or self._request_token
        self._lock = threading.Lock()
        self._token: AccessToken | None = None

    def __repr__(self) -> str:
        return f"TokenProvider(endpoint='{self._endpoint}', client_id='{self._client_id}')"

    def get_token(self) -> str:
        """The current access token, fetching a new one when there is none or it is about to expire."""
        with self._lock:
            if self._token is None or self._clock() >= self._token.expires_at - _REFRESH_MARGIN_SECONDS:
                self._token = self._fetch()
            return self._token.value

    def invalidate(self) -> None:
        """Forget the cached token, so the next :meth:`get_token` fetches a new one."""
        with self._lock:
            self._token = None

    def _request_token(self) -> AccessToken:
        body = urllib.parse.urlencode(
            {"grant_type": "client_credentials", "client_id": self._client_id, "client_secret": self._client_secret}
        ).encode()
        request = urllib.request.Request(
            self._endpoint, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        failure: str | None = None
        payload: dict[str, object] = {}
        try:
            with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS, context=self._ssl_context) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as error:
            failure = f"the token endpoint answered HTTP {error.code}"
        except (urllib.error.URLError, OSError, ValueError) as error:
            failure = f"the token endpoint could not be reached ({type(error).__name__})"
        # Raised outside the handler so the original exception, which can carry the request, is not chained.
        if failure is not None:
            raise ChronicleConnectionError(f"Could not obtain an access token: {failure}")

        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise ChronicleConnectionError("Could not obtain an access token: the response carried none")
        expires_in = payload.get("expires_in", 300)
        lifetime = float(expires_in) if isinstance(expires_in, (int, float, str)) else 300.0
        return AccessToken(token, self._clock() + lifetime)


class BearerTokenPlugin(grpc.AuthMetadataPlugin):
    """Attaches ``authorization: Bearer <token>`` to every gRPC call, asking the provider for a current token."""

    def __init__(self, provider: TokenProvider) -> None:
        self._provider = provider

    def __call__(self, context: grpc.AuthMetadataContext, callback: grpc.AuthMetadataPluginCallback) -> None:
        try:
            token = self._provider.get_token()
        except Exception as error:  # noqa: BLE001 - every failure must reach gRPC through the callback
            callback((), error)
            return
        callback((("authorization", f"Bearer {token}"),), None)
