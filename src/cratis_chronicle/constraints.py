# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Constraints the kernel enforces when events are appended.

A constraint is a class decorated with :func:`constraint` whose ``define`` method declares it::

    @constraint
    class UniqueUserName:
        def define(self, builder: ConstraintBuilder) -> None:
            (
                builder.unique("unique-user-name")
                .on(UserRegistered, "user_name")
                .on(UserNameChanged, "new_name")
                .removed_with(UserRemoved)
                .ignore_casing()
            )

An append that breaks a constraint is refused, and the refusal is reported as a
:class:`~cratis_chronicle.ConstraintViolation` on the append result.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from cratis_chronicle_contracts import events_constraints_pb2 as contracts
from cratis_chronicle_contracts import events_constraints_pb2_grpc

from .connection import ChronicleConnection
from .errors import InvalidArtifactError
from .events import event_type_of
from .serialization import camel_case

__all__ = [
    "ConstraintBuilder",
    "UniqueConstraintBuilder",
    "constraint",
    "Constraints",
    "registered_constraints",
]

C = TypeVar("C", bound=type)
_REGISTERED: list[type] = []


class UniqueConstraintBuilder:
    """Declares a unique constraint over properties of one or more event types."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._events: list[tuple[str, list[str]]] = []
        self._removed_with: list[str] = []
        self._ignore_casing = False
        self._message: str | None = None

    def on(self, event_class: type, *properties: str) -> UniqueConstraintBuilder:
        """The value of ``properties`` of ``event_class`` must be unique across event sources."""
        if not properties:
            raise InvalidArtifactError(
                f"The unique constraint '{self.name}' names no property of '{event_class.__qualname__}'"
            )
        self._events.append(
            (event_type_of(event_class).id, [".".join(camel_case(p) for p in prop.split(".")) for prop in properties])
        )
        return self

    def removed_with(self, event_class: type) -> UniqueConstraintBuilder:
        """Release the value when ``event_class`` is appended for the event source holding it."""
        self._removed_with.append(event_type_of(event_class).id)
        return self

    def ignore_casing(self) -> UniqueConstraintBuilder:
        """Compare values without regard to case."""
        self._ignore_casing = True
        return self

    def _contract(self) -> contracts.Constraint:
        if not self._events:
            raise InvalidArtifactError(f"The unique constraint '{self.name}' is on no event type")
        return contracts.Constraint(
            Name=self.name,
            Type=contracts.Unique,
            RemovedWith=self._removed_with,
            Definition=contracts.OneOf_UniqueConstraintDefinition_UniqueEventTypeConstraintDefinition(
                Value0=contracts.UniqueConstraintDefinition(
                    EventDefinitions=[
                        contracts.UniqueConstraintEventDefinition(EventTypeId=event_type_id, Properties=properties)
                        for event_type_id, properties in self._events
                    ],
                    IgnoreCasing=self._ignore_casing,
                )
            ),
        )


class _UniqueEventTypeBuilder:
    def __init__(self, name: str, event_classes: tuple[type, ...]) -> None:
        self.name = name
        self.event_type_ids = [event_type_of(cls).id for cls in event_classes]

    def _contract(self) -> contracts.Constraint:
        return contracts.Constraint(
            Name=self.name,
            Type=contracts.UniqueEventType,
            Definition=contracts.OneOf_UniqueConstraintDefinition_UniqueEventTypeConstraintDefinition(
                Value1=contracts.UniqueEventTypeConstraintDefinition(EventTypeIds=self.event_type_ids)
            ),
        )


class ConstraintBuilder:
    """Collects the constraints a ``define`` method declares."""

    def __init__(self) -> None:
        self._constraints: list[UniqueConstraintBuilder | _UniqueEventTypeBuilder] = []

    def unique(self, name: str) -> UniqueConstraintBuilder:
        """Declare that a property value must be unique."""
        builder = UniqueConstraintBuilder(name)
        self._constraints.append(builder)
        return builder

    def unique_event_type(self, name: str, *event_classes: type) -> None:
        """Declare that each event source may have at most one event of each of ``event_classes``."""
        self._constraints.append(_UniqueEventTypeBuilder(name, event_classes))

    def _contracts(self) -> list[contracts.Constraint]:
        return [builder._contract() for builder in self._constraints]


def constraint(cls: C) -> C:
    """Declare a class with a ``define(self, builder: ConstraintBuilder)`` method as a constraint declaration."""
    if not callable(getattr(cls, "define", None)):
        raise InvalidArtifactError(f"'{cls.__qualname__}' must have a define(self, builder) method")
    cls.__chronicle_constraint__ = True  # type: ignore[attr-defined]
    _REGISTERED.append(cls)
    return cls


def registered_constraints() -> list[type]:
    """Every class decorated with :func:`constraint` that has been imported so far."""
    return list(_REGISTERED)


class Constraints:
    """Registers constraints with the kernel."""

    def __init__(self, connection: ChronicleConnection, event_store: str) -> None:
        self._connection = connection
        self._event_store = event_store

    async def register(self, *declarations: object | Callable[[ConstraintBuilder], None]) -> None:
        """Register constraint declarations: objects with a ``define`` method, or functions taking the builder."""
        builder = ConstraintBuilder()
        for declaration in declarations:
            define = getattr(declaration, "define", declaration)
            define(builder)  # type: ignore[operator]
        constraints = builder._contracts()
        if not constraints:
            return
        stub = self._connection.stub(events_constraints_pb2_grpc.ConstraintsStub)
        await stub.Register(contracts.RegisterConstraintsRequest(EventStore=self._event_store, Constraints=constraints))
