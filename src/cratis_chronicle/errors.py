# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Errors raised by the Chronicle client."""

from __future__ import annotations

from collections.abc import Sequence

__all__ = [
    "ChronicleCommandError",
    "ChronicleConnectionError",
    "ChronicleError",
    "InvalidArtifactError",
    "UnknownEventTypeError",
]


class ChronicleError(Exception):
    """Base class for every error the Chronicle client raises, other than connection-string parsing."""


class ChronicleConnectionError(ChronicleError):
    """The client could not connect or authenticate to the kernel."""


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
