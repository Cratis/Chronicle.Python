# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Concepts: domain value types that travel as the primitive they wrap.

The Python counterpart of .NET's ``ConceptAs<T>``::

    @concept
    @dataclass(frozen=True)
    class AuthorId:
        value: UUID

An ``AuthorId`` serializes as its UUID string, and its JSON schema describes a UUID rather than an object.
"""

from __future__ import annotations

import dataclasses
from typing import TypeVar, get_type_hints

from .errors import InvalidArtifactError

__all__ = ["concept", "is_concept"]

C = TypeVar("C", bound=type)


def concept(cls: C) -> C:
    """Mark a dataclass with exactly one field named ``value`` as a concept."""
    if not dataclasses.is_dataclass(cls):
        raise InvalidArtifactError(f"'{cls.__qualname__}' must be a dataclass to be a concept")
    fields = dataclasses.fields(cls)
    if len(fields) != 1 or fields[0].name != "value":
        raise InvalidArtifactError(f"'{cls.__qualname__}' must have exactly one field, named 'value', to be a concept")
    cls.__concept__ = get_type_hints(cls)["value"]  # type: ignore[attr-defined]
    return cls


def is_concept(cls: object) -> bool:
    """Whether ``cls`` was decorated with :func:`concept`."""
    return isinstance(cls, type) and hasattr(cls, "__concept__")
