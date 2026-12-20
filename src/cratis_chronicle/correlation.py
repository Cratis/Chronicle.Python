# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Correlation ids, causation and the identity events are appended under.

Each is held in a :class:`contextvars.ContextVar`, so it flows through ``async`` code and stays separate per request
or task, the way ``AsyncLocal`` carries them in the .NET client.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import Iterator, Mapping
from contextvars import ContextVar
from datetime import datetime, timezone

from .events import SYSTEM_IDENTITY, Causation, Identity

__all__ = [
    "causation",
    "current_causation",
    "current_correlation_id",
    "current_identity",
    "correlation",
    "identity",
]

_CORRELATION_ID: ContextVar[uuid.UUID | None] = ContextVar("chronicle_correlation_id", default=None)
_CAUSATION: ContextVar[tuple[Causation, ...]] = ContextVar("chronicle_causation", default=())
_IDENTITY: ContextVar[Identity | None] = ContextVar("chronicle_identity", default=None)


def _scoped_correlation_id() -> uuid.UUID | None:
    return _CORRELATION_ID.get()


def current_correlation_id() -> uuid.UUID:
    """The correlation id of the current context; a new one is created when none is set."""
    value = _CORRELATION_ID.get()
    if value is None:
        value = uuid.uuid4()
        _CORRELATION_ID.set(value)
    return value


@contextlib.contextmanager
def correlation(correlation_id: uuid.UUID | None = None) -> Iterator[uuid.UUID]:
    """Run a block under a correlation id: ``with correlation(request_id): await event_log.append(...)``."""
    value = correlation_id or uuid.uuid4()
    token = _CORRELATION_ID.set(value)
    try:
        yield value
    finally:
        _CORRELATION_ID.reset(token)


def current_causation() -> tuple[Causation, ...]:
    """The causation chain of the current context."""
    return _CAUSATION.get()


@contextlib.contextmanager
def causation(type: str, properties: Mapping[str, str] | None = None) -> Iterator[None]:
    """Add a link to the causation chain for the duration of a block."""
    link = Causation(type=type, occurred=datetime.now(timezone.utc), properties=dict(properties or {}))
    token = _CAUSATION.set((*_CAUSATION.get(), link))
    try:
        yield
    finally:
        _CAUSATION.reset(token)


def current_identity() -> Identity:
    """The identity events are appended under; the system identity when none is set."""
    return _IDENTITY.get() or SYSTEM_IDENTITY


@contextlib.contextmanager
def identity(value: Identity) -> Iterator[None]:
    """Append events as ``value`` for the duration of a block."""
    token = _IDENTITY.set(value)
    try:
        yield
    finally:
        _IDENTITY.reset(token)
