# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Read models: the state reducers and projections build from events, and reading it back."""

from __future__ import annotations

import enum
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar, cast, overload
from uuid import UUID

from cratis_chronicle_contracts import (
    readmodelexplorer_pb2,
    readmodelexplorer_pb2_grpc,
    readmodels_pb2,
    readmodels_pb2_grpc,
)
from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from ._wire import ensure_query_succeeded, from_bcl_guid, parse_datetime
from .connection import ChronicleConnection
from .errors import InvalidArtifactError
from .event_sequences import EVENT_LOG, deserialize_event, event_context_from_contract
from .event_types import EventTypes
from .events import AppendedEvent
from .schemas import json_schema_text
from .serialization import deserialize, from_json

__all__ = [
    "ReadModelDescriptor",
    "ReadModelObserverType",
    "ReadModelSnapshot",
    "ReadModels",
    "read_model",
    "read_model_descriptor_of",
]

C = TypeVar("C", bound=type)
T = TypeVar("T")
_ATTRIBUTE = "__chronicle_read_model__"
_UNLIMITED_EVENT_COUNT = (1 << 64) - 1
_MAX_PAGE_SIZE = (1 << 31) - 1

MONGODB_SINK = "MongoDB"
NO_SINK = "None"


@dataclass(frozen=True, slots=True)
class ReadModelDescriptor:
    """How a read model class is known to the kernel."""

    id: str
    container_name: str
    display_name: str
    passive: bool = False


@dataclass(frozen=True, slots=True)
class ReadModelSnapshot(Generic[T]):
    """State after applying a correlation group, with its events and the first event's timestamp."""

    instance: T
    events: tuple[AppendedEvent, ...]
    occurred: datetime | None
    correlation_id: UUID | None


class ReadModelObserverType(enum.IntEnum):
    """What produces a read model."""

    NOT_SET = 0
    REDUCER = 1
    PROJECTION = 2


@overload
def read_model(cls: C, /) -> C: ...


@overload
def read_model(
    *,
    id: str | None = None,
    container_name: str | None = None,
    display_name: str | None = None,
    passive: bool = False,
) -> Callable[[C], C]: ...


def read_model(
    cls: C | None = None,
    /,
    *,
    id: str | None = None,
    container_name: str | None = None,
    display_name: str | None = None,
    passive: bool = False,
) -> C | Callable[[C], C]:
    """Optionally name a read model class or make it passive, so it is built on demand instead of stored."""

    def decorate(target: C) -> C:
        identifier = id or target.__name__
        setattr(
            target,
            _ATTRIBUTE,
            ReadModelDescriptor(identifier, container_name or identifier, display_name or target.__name__, passive),
        )
        return target

    return decorate(cls) if cls is not None else decorate


def read_model_descriptor_of(cls: type) -> ReadModelDescriptor:
    """The :class:`ReadModelDescriptor` of a read model class, decorated or not."""
    descriptor = cls.__dict__.get(_ATTRIBUTE)
    return descriptor if descriptor is not None else ReadModelDescriptor(cls.__name__, cls.__name__, cls.__name__)


def _non_passive_model_id(cls: type, operation: str) -> str:
    descriptor = read_model_descriptor_of(cls)
    if descriptor.passive:
        raise InvalidArtifactError(
            f"Cannot {operation} for passive read model '{descriptor.id}'; only reads by key are supported"
        )
    return descriptor.id


class ReadModels:
    """Registers read models with the kernel and reads instances back."""

    def __init__(
        self,
        connection: ChronicleConnection,
        event_store: str,
        namespace: str,
        *,
        event_types: EventTypes | None = None,
    ) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace
        self._event_types = event_types if event_types is not None else EventTypes(connection, event_store)
        self._passive_readers: dict[type, Callable[[str], Awaitable[object | None]]] = {}

    def _set_passive_reader(self, cls: type, read: Callable[[str], Awaitable[object | None]]) -> None:
        self._passive_readers[cls] = read

    def _clear_passive_readers(self) -> None:
        self._passive_readers.clear()

    @property
    def _stub(self) -> readmodels_pb2_grpc.ReadModelsStub:
        return self._connection.stub(readmodels_pb2_grpc.ReadModelsStub)

    async def register(
        self,
        cls: type,
        *,
        observer_type: ReadModelObserverType = ReadModelObserverType.NOT_SET,
        observer_id: str = "",
        sink_type: str = MONGODB_SINK,
    ) -> None:
        """Register a read model class, with its JSON schema, with the kernel."""
        descriptor = read_model_descriptor_of(cls)
        # A non-empty configuration id makes protobuf-net on the kernel see a Guid rather than none.
        sink = (
            readmodels_pb2.SinkDefinition(TypeId=NO_SINK)
            if descriptor.passive
            else readmodels_pb2.SinkDefinition(ConfigurationId=bcl_pb2.Guid(lo=1, hi=0), TypeId=sink_type)
        )
        definition = readmodels_pb2.ReadModelDefinition(
            Type=readmodels_pb2.ReadModelType(Identifier=descriptor.id),
            ContainerName=descriptor.container_name,
            DisplayName=descriptor.display_name,
            Sink=sink,
            Schema=json_schema_text(cls),
            ObserverType=readmodels_pb2.ReadModelObserverType.Value(observer_type.name.title().replace("_", "")),
            ObserverIdentifier=observer_id,
        )
        await self._stub.RegisterMany(
            readmodels_pb2.RegisterManyRequest(
                EventStore=self._event_store,
                Owner=readmodels_pb2.Client,
                ReadModels=[definition],
                Source=readmodels_pb2.Code,
            )
        )

    async def get_instance_by_key(self, cls: type[T], key: str, *, event_sequence_id: str = EVENT_LOG) -> T | None:
        """The read model instance for a key, typically an event source id, or ``None`` when there is none.

        Passive reads require a registered reducer and use its event sequence.
        """
        descriptor = read_model_descriptor_of(cls)
        if descriptor.passive:
            passive_reader = self._passive_readers.get(cls)
            if passive_reader is None:
                raise InvalidArtifactError(f"Register a reducer before reading passive read model '{descriptor.id}'")
            return cast("T | None", await passive_reader(str(key)))
        response = await self._stub.GetInstanceByKey(
            readmodels_pb2.GetInstanceByKeyRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModelIdentifier=descriptor.id,
                EventSequenceId=event_sequence_id,
                ReadModelKey=str(key),
            )
        )
        if not response.ReadModel or response.ReadModel == "null":
            return None
        data = json.loads(response.ReadModel)
        if not data:
            return None
        return deserialize(cls, data)  # type: ignore[no-any-return]

    async def get_all_instances(
        self, cls: type[T], *, event_sequence_id: str = EVENT_LOG, event_count: int | None = None
    ) -> list[T]:
        """Get all instances, or rebuild their state from the first ``event_count`` events when given."""
        model_id = _non_passive_model_id(cls, "list instances")
        response = await self._stub.GetAllInstances(
            readmodels_pb2.GetAllInstancesRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModelIdentifier=model_id,
                EventSequenceId=event_sequence_id,
                EventCount=_UNLIMITED_EVENT_COUNT if event_count is None else event_count,
            )
        )
        return [from_json(cls, instance) for instance in response.Instances]

    async def get_instances(self, cls: type[T], *, skip: int = 0, take: int = 50) -> list[T]:
        """Get a window of instances from the materialized sink, without replaying events."""
        model_id = _non_passive_model_id(cls, "list instances")
        if take <= 0:
            return []
        skip = max(0, skip)
        page, local_skip = divmod(skip, take)
        page_size = take
        if local_skip:
            # The kernel offsets by Page * PageSize; fetch a covering range for a non-aligned skip.
            page, page_size, local_skip = 0, min(_MAX_PAGE_SIZE, skip + take), skip
        stub = self._connection.stub(readmodels_pb2_grpc.MaterializedReadModelsStub)
        response = await stub.GetInstances(
            readmodels_pb2.GetInstancesRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModel=model_id,
                Page=page,
                PageSize=page_size,
            )
        )
        return [from_json(cls, instance) for instance in response.Instances[local_skip : local_skip + take]]

    async def get_snapshots_by_key(
        self, cls: type[T], key: str, *, event_sequence_id: str = EVENT_LOG
    ) -> list[ReadModelSnapshot[T]]:
        """Replay a projection-backed instance, returning its snapshots by correlation group, oldest first."""
        model_id = _non_passive_model_id(cls, "get snapshots")
        stub = self._connection.stub(readmodelexplorer_pb2_grpc.ReadModelExplorerStub)
        response = await stub.AllSnapshotsForReadModel(
            readmodelexplorer_pb2.AllSnapshotsForReadModelRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModel=model_id,
                ReadModelKey=str(key),
                EventSequenceId=event_sequence_id,
            )
        )
        ensure_query_succeeded(response, "get read model snapshots")
        return [
            ReadModelSnapshot(
                instance=from_json(cls, snapshot.Instance),
                events=tuple(self._snapshot_event(event) for event in snapshot.Events),
                occurred=parse_datetime(snapshot.Occurred.Value),
                correlation_id=from_bcl_guid(snapshot.CorrelationId) if snapshot.HasField("CorrelationId") else None,
            )
            for snapshot in response.Data
        ]

    def _snapshot_event(self, event: readmodelexplorer_pb2.Event) -> AppendedEvent:
        context = event_context_from_contract(event.Context, self._event_store, self._namespace)
        return AppendedEvent(context, deserialize_event(self._event_types, context.event_type.id, event.Content))
