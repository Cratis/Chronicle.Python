# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Conversions between Python values and the primitives the generated contracts carry."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from .errors import ChronicleCommandError

_FRACTION = re.compile(r"\.(\d+)")


def to_bcl_guid(value: uuid.UUID) -> bcl_pb2.Guid:
    """Convert a UUID to a ``bcl.Guid``.

    A .NET ``Guid`` is mixed-endian, which is exactly :attr:`uuid.UUID.bytes_le`; ``bcl.Guid`` splits those 16 bytes
    into two little-endian 64-bit halves.
    """
    raw = value.bytes_le
    return bcl_pb2.Guid(lo=int.from_bytes(raw[:8], "little"), hi=int.from_bytes(raw[8:], "little"))


def from_bcl_guid(value: bcl_pb2.Guid) -> uuid.UUID:
    """Convert a ``bcl.Guid`` to a UUID. The inverse of :func:`to_bcl_guid`."""
    return uuid.UUID(bytes_le=value.lo.to_bytes(8, "little") + value.hi.to_bytes(8, "little"))


def format_datetime(value: datetime) -> str:
    """Format a datetime as the ISO 8601 string a ``SerializableDateTimeOffset`` carries. Naive values are UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def parse_datetime(value: str) -> datetime | None:
    """Parse the ISO 8601 string of a ``SerializableDateTimeOffset``.

    .NET writes up to seven fractional digits and ``Z``; :meth:`datetime.fromisoformat` on Python 3.10 accepts neither.
    """
    if not value:
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    text = _FRACTION.sub(lambda match: "." + match.group(1)[:6].ljust(6, "0"), text, count=1)
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


class _CommandResult(Protocol):
    IsAuthorized: bool
    AuthorizationFailureReason: str

    @property
    def ExceptionMessages(self) -> Any: ...  # noqa: N802 - generated contract naming

    @property
    def ValidationResults(self) -> Any: ...  # noqa: N802 - generated contract naming


def ensure_command_succeeded(result: _CommandResult, operation: str) -> None:
    """Raise :class:`ChronicleCommandError` when a ``CommandResult`` reports a failure."""
    if not result.IsAuthorized:
        raise ChronicleCommandError(operation, [result.AuthorizationFailureReason or "Not authorized"])
    messages = list(result.ExceptionMessages)
    messages.extend(validation.Message for validation in result.ValidationResults if validation.Severity >= 3)
    if messages:
        raise ChronicleCommandError(operation, messages)


class _QueryResult(Protocol):
    IsAuthorized: bool

    @property
    def ExceptionMessages(self) -> Any: ...  # noqa: N802 - generated contract naming


def ensure_query_succeeded(result: _QueryResult, operation: str) -> None:
    """Raise :class:`ChronicleCommandError` when a ``QueryResult`` reports a failure."""
    if not result.IsAuthorized:
        raise ChronicleCommandError(operation, ["Not authorized"])
    messages = list(result.ExceptionMessages)
    if messages:
        raise ChronicleCommandError(operation, messages)
