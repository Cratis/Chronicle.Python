# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Declarative projections: describe how events map onto a read model, and the kernel maintains it.

A projection is a class decorated with :func:`projection` whose ``define`` method describes the mapping::

    @projection(Book)
    class BookProjection:
        def define(self, builder: ProjectionBuilder) -> None:
            builder.from_(BookAdded).set("title").set("added", from_context="occurred")
            builder.from_(BookBorrowed).increment("times_borrowed").set_value("available", False)
            builder.join(AuthorRenamed, on="author_id").set("author_name", from_="name")
            builder.children("reviews", identified_by="review_id").from_(ReviewWritten, key="review_id").set("text")
            builder.removed_with(BookRemoved)

Properties are named as Python attributes (``times_borrowed``); they are sent as the camelCase names the read model
and event carry on the wire. Properties with the same name on the event and the read model are mapped
automatically unless :meth:`ProjectionBuilder.no_auto_map` is called. Unlike reducers, projections run inside the
kernel, so they keep working while the client is down.
"""

from __future__ import annotations

import asyncio
import dataclasses
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

import grpc
from cratis_chronicle_contracts import projections_pb2, projections_pb2_grpc

from .connection import ChronicleConnection
from .errors import ChronicleError, InvalidArtifactError
from .event_sequences import EVENT_LOG
from .events import EventType, event_type_of
from .read_models import ReadModelObserverType, ReadModels, read_model_descriptor_of
from .serialization import camel_case, to_json
from .tags import _tags_of

__all__ = [
    "ChildrenBuilder",
    "FromBuilder",
    "JoinBuilder",
    "ProjectionBuilder",
    "ProjectionDescriptor",
    "ProjectionRegistrationError",
    "Projections",
    "projection",
    "projection_descriptor_of",
    "registered_projections",
]

C = TypeVar("C", bound=type)
_ATTRIBUTE = "__chronicle_projection__"
_REGISTERED: dict[type, ProjectionDescriptor] = {}
EVENT_SOURCE_ID = "$eventSourceId"


def _path(name: str) -> str:
    """A Python attribute path (``address.street_name``) as its wire path (``address.streetName``)."""
    return ".".join(camel_case(segment) for segment in name.split("."))


class _Mappings:
    """The property mappings of one event: read model property -> kernel expression."""

    def __init__(self) -> None:
        self.properties: dict[str, str] = {}

    def set(self, target: str, *, from_: str | None = None, from_context: str | None = None) -> _Mappings:
        """Set ``target`` from the event property ``from_`` (default: the same name) or a context property."""
        if from_context is not None:
            self.properties[_path(target)] = f"$eventContext({camel_case(from_context)})"
        else:
            self.properties[_path(target)] = _path(from_ or target)
        return self

    def set_value(self, target: str, value: Any) -> _Mappings:
        """Set ``target`` to a constant."""
        self.properties[_path(target)] = "$null" if value is None else f"$value({_constant(value)})"
        return self

    def set_from_event_source_id(self, target: str) -> _Mappings:
        """Set ``target`` to the id of the event source the event was appended for."""
        self.properties[_path(target)] = EVENT_SOURCE_ID
        return self

    def add(self, target: str, from_: str) -> _Mappings:
        """Add the event property ``from_`` to ``target``."""
        self.properties[_path(target)] = f"$add({_path(from_)})"
        return self

    def subtract(self, target: str, from_: str) -> _Mappings:
        """Subtract the event property ``from_`` from ``target``."""
        self.properties[_path(target)] = f"$subtract({_path(from_)})"
        return self

    def increment(self, target: str) -> _Mappings:
        """Add one to ``target``."""
        self.properties[_path(target)] = "$increment"
        return self

    def decrement(self, target: str) -> _Mappings:
        """Subtract one from ``target``."""
        self.properties[_path(target)] = "$decrement"
        return self

    def count(self, target: str) -> _Mappings:
        """Count the events of this type into ``target``."""
        self.properties[_path(target)] = "$count"
        return self


def _constant(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


class FromBuilder(_Mappings):
    """Maps one event type onto the read model. Returned by :meth:`ProjectionBuilder.from_`."""

    def __init__(self, event_class: type, key: str | None, parent_key: str | None) -> None:
        super().__init__()
        self.event_class = event_class
        self.key = _path(key) if key else EVENT_SOURCE_ID
        self.parent_key = _path(parent_key) if parent_key else None

    def _contract(self) -> projections_pb2.KeyValuePair_EventType_FromDefinition:
        definition = projections_pb2.FromDefinition(Properties=self.properties, Key=self.key)
        if self.parent_key is not None:
            definition.ParentKey = self.parent_key
        return projections_pb2.KeyValuePair_EventType_FromDefinition(
            Key=_event_type(self.event_class), Value=definition
        )


class JoinBuilder(_Mappings):
    """Maps an event of another event source onto read models referring to it. See :meth:`ProjectionBuilder.join`."""

    def __init__(self, event_class: type, on: str) -> None:
        super().__init__()
        self.event_class = event_class
        self.on = _path(on)

    def _contract(self) -> projections_pb2.KeyValuePair_EventType_JoinDefinition:
        return projections_pb2.KeyValuePair_EventType_JoinDefinition(
            Key=_event_type(self.event_class),
            Value=projections_pb2.JoinDefinition(On=self.on, Properties=self.properties, Key=EVENT_SOURCE_ID),
        )


@dataclass
class _Removal:
    event_class: type
    key: str
    parent_key: str | None = None


class _Definition:
    """What a projection and its children have in common: from, join and removal declarations."""

    def __init__(self) -> None:
        self._from: list[FromBuilder] = []
        self._join: list[JoinBuilder] = []
        self._removed_with: list[_Removal] = []
        self._children: dict[str, ChildrenBuilder] = {}
        self._auto_map = True
        self._not_auto_mapped: list[str] = []

    def from_(self, event_class: type, *, key: str | None = None, parent_key: str | None = None) -> FromBuilder:
        """Map an event type onto the read model.

        ``key`` is the event property identifying the read model instance; by default it is the event source id.
        """
        builder = FromBuilder(event_class, key, parent_key)
        self._from.append(builder)
        return builder

    def join(self, event_class: type, *, on: str) -> JoinBuilder:
        """Map an event of another event source onto read models whose ``on`` property holds its event source id."""
        builder = JoinBuilder(event_class, on)
        self._join.append(builder)
        return builder

    def removed_with(self, event_class: type, *, key: str | None = None, parent_key: str | None = None) -> None:
        """Remove the read model instance (or child) when this event is appended."""
        self._removed_with.append(
            _Removal(event_class, _path(key) if key else EVENT_SOURCE_ID, _path(parent_key) if parent_key else None)
        )

    def children(self, property: str, *, identified_by: str) -> ChildrenBuilder:
        """Maintain a collection of child objects on the ``property`` of the read model."""
        builder = ChildrenBuilder(identified_by)
        self._children[_path(property)] = builder
        return builder

    def no_auto_map(self) -> None:
        """Map only the properties declared explicitly."""
        self._auto_map = False

    def _auto_map_contract(self) -> int:
        return int(projections_pb2.Enabled if self._auto_map else projections_pb2.Disabled)

    def _removed_with_contracts(self) -> list[projections_pb2.KeyValuePair_EventType_RemovedWithDefinition]:
        return [
            projections_pb2.KeyValuePair_EventType_RemovedWithDefinition(
                Key=_event_type(removal.event_class),
                Value=projections_pb2.RemovedWithDefinition(Key=removal.key, ParentKey=removal.parent_key or ""),
            )
            for removal in self._removed_with
        ]


class ChildrenBuilder(_Definition):
    """Maps events onto a collection of children. Returned by :meth:`ProjectionBuilder.children`."""

    def __init__(self, identified_by: str) -> None:
        super().__init__()
        self.identified_by = _path(identified_by)

    def from_(self, event_class: type, *, key: str | None = None, parent_key: str | None = None) -> FromBuilder:
        """Map an event onto a child: ``key`` identifies the child, ``parent_key`` the parent (its event source)."""
        return super().from_(event_class, key=key, parent_key=parent_key or EVENT_SOURCE_ID)

    def _contract(self) -> projections_pb2.ChildrenDefinition:
        return projections_pb2.ChildrenDefinition(
            IdentifiedBy=self.identified_by,
            From=[builder._contract() for builder in self._from],
            Join=[builder._contract() for builder in self._join],
            Children={name: child._contract() for name, child in self._children.items()},
            RemovedWith=self._removed_with_contracts(),
            AutoMap=self._auto_map_contract(),
            NoAutoMapProperties=self._not_auto_mapped,
        )


class ProjectionBuilder(_Definition):
    """Describes a projection. Passed to the ``define`` method of a class decorated with :func:`projection`."""

    def __init__(self, read_model: type) -> None:
        super().__init__()
        self.read_model = read_model
        self._rewindable = True

    def not_rewindable(self) -> None:
        """The projection only moves forward; it is never replayed from the start of the event sequence."""
        self._rewindable = False


@dataclass(frozen=True, slots=True)
class ProjectionDescriptor:
    """How a projection class is registered with the kernel."""

    id: str
    read_model: type
    event_sequence_id: str = EVENT_LOG
    active: bool = True
    tags: tuple[str, ...] = field(default_factory=tuple)
    # Set for a model-bound read model: describes the projection from the annotations on the class itself, so the
    # class is registered as it is instead of being instantiated for its ``define`` method.
    define: Callable[[ProjectionBuilder], None] | None = None

    @property
    def identifier(self) -> str:
        """The projection id; a model-bound projection without an explicit id is named after its read model."""
        return self.id or read_model_descriptor_of(self.read_model).id


def projection(
    read_model: type, *, id: str | None = None, event_sequence: str = EVENT_LOG, active: bool = True
) -> Callable[[C], C]:
    """Declare a class with a ``define(self, builder)`` method as the projection of ``read_model``."""
    if not isinstance(read_model, type):
        raise InvalidArtifactError("@projection takes the read model class: @projection(MyReadModel)")

    def decorate(target: C) -> C:
        if not callable(getattr(target, "define", None)):
            raise InvalidArtifactError(f"'{target.__qualname__}' must have a define(self, builder) method")
        descriptor = ProjectionDescriptor(id or target.__name__, read_model, event_sequence, active)
        setattr(target, _ATTRIBUTE, descriptor)
        _REGISTERED[target] = descriptor
        return target

    return decorate


def projection_descriptor_of(cls: type) -> ProjectionDescriptor | None:
    """The :class:`ProjectionDescriptor` of a class decorated with :func:`projection`."""
    return cls.__dict__.get(_ATTRIBUTE)


def registered_projections() -> dict[type, ProjectionDescriptor]:
    """Every class decorated with :func:`projection` that has been imported so far."""
    return dict(_REGISTERED)


def _event_type(event_class: type) -> projections_pb2.EventType:
    descriptor: EventType = event_type_of(event_class)
    return projections_pb2.EventType(Id=descriptor.id, Generation=descriptor.generation)


def _initial_state(read_model: type) -> str:
    try:
        return to_json(read_model())
    except Exception:  # noqa: BLE001 - a read model without defaults starts out empty
        return "{}"


def _class_of(artifact: object) -> type:
    """A projection instance's class, or a model-bound read model class, which is registered as it is."""
    return artifact if isinstance(artifact, type) else type(artifact)


def build_definition(instance: object) -> projections_pb2.ProjectionDefinition:
    """Build the wire definition of a projection instance or a model-bound read model class."""
    cls = _class_of(instance)
    descriptor = projection_descriptor_of(cls)
    if descriptor is None or (isinstance(instance, type) and descriptor.define is None):
        raise InvalidArtifactError(f"'{cls.__qualname__}' is not a projection. Decorate it with @projection(ReadModel)")
    read_model = read_model_descriptor_of(descriptor.read_model)
    if read_model.passive:
        raise InvalidArtifactError(f"Passive read model '{read_model.id}' requires a reducer, not a projection")
    builder = ProjectionBuilder(descriptor.read_model)
    if descriptor.define is not None:
        descriptor.define(builder)
    else:
        instance.define(builder)  # type: ignore[attr-defined]
    if not builder._from and not builder._join and not builder._children:
        raise InvalidArtifactError(f"The projection '{descriptor.identifier}' maps no events")
    return projections_pb2.ProjectionDefinition(
        EventSequenceId=descriptor.event_sequence_id,
        Identifier=descriptor.identifier,
        ReadModel=read_model.id,
        IsActive=descriptor.active,
        IsRewindable=builder._rewindable,
        InitialModelState=_initial_state(descriptor.read_model)
        if dataclasses.is_dataclass(descriptor.read_model)
        else "{}",
        From=[from_builder._contract() for from_builder in builder._from],
        Join=[join_builder._contract() for join_builder in builder._join],
        Children={name: child._contract() for name, child in builder._children.items()},
        RemovedWith=builder._removed_with_contracts(),
        AutoMap=builder._auto_map_contract(),
        NoAutoMapProperties=builder._not_auto_mapped,
        Tags=_tags_of(cls),
    )


class ProjectionRegistrationError(ChronicleError):
    """The kernel accepted a projection registration but could not apply it."""


class Projections:
    """Registers projections with the kernel."""

    def __init__(
        self, connection: ChronicleConnection, read_models: ReadModels, event_store: str, registrant: str
    ) -> None:
        self._connection = connection
        self._read_models = read_models
        self._event_store = event_store
        self._registrant = registrant

    async def register(self, *instances: object, wait_timeout: float = 60.0) -> None:
        """Register projection instances, with their read models, and wait for the kernel to apply them."""
        if not instances:
            return
        definitions = [build_definition(instance) for instance in instances]
        for instance in instances:
            descriptor = projection_descriptor_of(_class_of(instance))
            assert descriptor is not None
            await self._read_models.register(
                descriptor.read_model,
                observer_type=ReadModelObserverType.PROJECTION,
                observer_id=descriptor.identifier,
            )
        stub = self._connection.stub(projections_pb2_grpc.ProjectionsStub)
        await stub.Register(
            projections_pb2.RegisterRequest(
                EventStore=self._event_store,
                Owner=projections_pb2.PROJECTION_OWNER_Client,
                Projections=definitions,
                Registrant=self._registrant,
                ConnectionId=self._connection.lifecycle.connection_id or "",
            )
        )
        await self._wait_until_applied(stub, wait_timeout)

    async def _wait_until_applied(self, stub: projections_pb2_grpc.ProjectionsStub, timeout: float) -> None:
        # The kernel takes a registration in at once and applies it in the background; ask until it has. Without a
        # registrant there is nothing to ask about.
        if not self._registrant:
            return
        request = projections_pb2.GetRegistrationStatusRequest(
            EventStore=self._event_store, Registrant=self._registrant
        )
        delay = 0.05
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            try:
                status = await stub.GetRegistrationStatus(request)
            except grpc.aio.AioRpcError as error:
                if error.code() == grpc.StatusCode.UNIMPLEMENTED:
                    return
                raise
            if status.State == projections_pb2.Applied:
                return
            if status.State == projections_pb2.Failed:
                raise ProjectionRegistrationError(f"The kernel could not apply the projections: {status.Failure}")
            if loop.time() > deadline:
                return
            await asyncio.sleep(delay)
            delay = min(delay * 2, 2.0)
