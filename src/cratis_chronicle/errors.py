# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Errors raised by the Chronicle client."""

from __future__ import annotations

from collections.abc import Sequence

__all__ = [
    "ChronicleCommandError",
    "ChronicleConnectionError",
    "ChronicleError",
    "IncompatibleServerError",
    "InsecureTransportError",
    "InvalidArtifactError",
    "TokenAuthorizationError",
    "TokenError",
    "TokenRequestError",
    "TokenResponseError",
    "UnknownEventTypeError",
]


class ChronicleError(Exception):
    """Base class for every error the Chronicle client raises, other than connection-string parsing."""


class ChronicleConnectionError(ChronicleError):
    """The client could not connect or authenticate to the kernel."""


class IncompatibleServerError(ChronicleConnectionError):
    """The kernel does not serve the wire contracts expected by the client."""

    def __init__(self, message: str, *, endpoint: str, incompatibilities: Sequence[str]) -> None:
        super().__init__(message)
        self.endpoint = endpoint
        self.incompatibilities = tuple(incompatibilities)


class InsecureTransportError(ChronicleConnectionError):
    """The options would send the client secret or an access token over an unencrypted connection to a remote host."""


class TokenError(ChronicleConnectionError):
    """Base class for failures to obtain an access token. Messages never contain the client secret or a token."""


class TokenRequestError(TokenError):
    """The token request could not be completed: a network, TLS or timeout failure, or an unexpected HTTP status."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        self.status = status
        super().__init__(message)


class TokenAuthorizationError(TokenError):
    """The token endpoint rejected the client credentials, for example with an OAuth ``invalid_client`` error."""

    def __init__(self, status: int, error: str | None, description: str | None) -> None:
        self.status = status
        self.error = error
        self.description = description
        detail = ": ".join(part for part in (error, description) if part)
        super().__init__(
            f"The token endpoint rejected the client credentials (HTTP {status}){': ' + detail if detail else ''}"
        )


class TokenResponseError(TokenError):
    """The token endpoint answered successfully but the response is not a usable token response."""


class ChronicleCommandError(ChronicleError):
    """The kernel refused or failed an operation."""

    def __init__(self, operation: str, messages: Sequence[str]) -> None:
        self.operation = operation
        self.messages = tuple(messages)
        super().__init__(f"Chronicle could not {operation}: {'; '.join(self.messages)}")


class UnknownEventTypeError(ChronicleError):
    """A value was used as an event, but its class is not decorated with :func:`cratis_chronicle.event_type`."""

    def __init__(self, cls: type) -> None:
        super().__init__(f"'{cls.__qualname__}' is not an event type. Decorate it with @event_type")


class InvalidArtifactError(ChronicleError):
    """A reactor, reducer, projection or read model is declared incorrectly."""
