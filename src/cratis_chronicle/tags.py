# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Named event tags and static tags for event and observer classes."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

__all__ = ["NamedTag", "tag"]

C = TypeVar("C", bound=type)
_ATTRIBUTE = "__chronicle_tags__"


@dataclass(frozen=True, slots=True)
class NamedTag:
    """A nonblank name and an exact, opaque string value, which may be empty."""

    name: str
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A named tag requires a nonblank name")
        if not isinstance(self.value, str):
            raise ValueError("A named tag requires a string value")


def tag(*tags: str) -> Callable[[C], C]:
    """Label an event, reactor, reducer, or projection class with static tags.

    Stack decorators to add tags in top-to-bottom order. Blank tags and duplicates are ignored.
    """
    declared = tuple(value for value in tags if value.strip())

    def decorate(cls: C) -> C:
        setattr(cls, _ATTRIBUTE, tuple(dict.fromkeys((*declared, *vars(cls).get(_ATTRIBUTE, ())))))
        return cls

    return decorate


def _tags_of(cls: type) -> tuple[str, ...]:
    """Read a class's tags, with its own tags before inherited tags."""
    return tuple(dict.fromkeys(value for base in cls.__mro__ for value in vars(base).get(_ATTRIBUTE, ())))
