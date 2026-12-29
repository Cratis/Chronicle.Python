# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Read models: the state reducers and projections build from events, and reading it back."""

from __future__ import annotations

import enum
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable, Iterator
from contextlib import aclosing, asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar, cast, overload
from uuid import UUID

import grpc
from cratis_chronicle_contracts import (
    readmodelexplorer_pb2,
    readmodelexplorer_pb2_grpc,
    readmodels_pb2,
    readmodels_pb2_grpc,
)
from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from ._read_retry import _retry_read
from ._telemetry import read_model_query
from ._wire import ensure_query_succeeded, from_bcl_guid, parse_datetime
from .connection import ChronicleConnection
from .errors import ChronicleConnectionError, InvalidArtifactError
from .event_sequences import EVENT_LOG, deserialize_event, event_context_from_contract
from .event_types import EventTypes
from .events import AppendedEvent
from .external_services import EXTERNAL_SERVICE_SINK, ExternalServiceReplay, external_service_sink_of
from .schemas import json_schema_text
from .serialization import from_json, from_wire, load_json

__all__ = [
    "ReadModelChangeType",
    "ReadModelChangeset",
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


class ReadModelChangeType(enum.IntEnum):
    """How a read model instance changed."""

    ADDED = 0
    MODIFIED = 1
    REMOVED = 2


@dataclass(frozen=True, slots=True)
class ReadModelChangeset(Generic[T]):
    """A live change to an instance and the metadata of the event that caused it, when available."""

    namespace: str
    model_key: str
    instance: T | None
    removed: bool
    change_type: ReadModelChangeType
    event_sequence_number: int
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


def _sink_definition(cls: type, descriptor: ReadModelDescriptor, sink_type: str) -> readmodels_pb2.SinkDefinition:
    external = external_service_sink_of(cls)
    if external is not None:
        if descriptor.passive:
            raise InvalidArtifactError(
                f"Passive read model '{descriptor.id}' has no storage, so it cannot be stored in the external service "
                f"'{external.service}'"
            )
        if sink_type != MONGODB_SINK:
            raise InvalidArtifactError(
                f"Read model '{descriptor.id}' is stored in the external service '{external.service}', "
                f"so it cannot also use the '{sink_type}' sink"
            )
        return readmodels_pb2.SinkDefinition(
            ConfigurationId=bcl_pb2.Guid(lo=1, hi=0),
            TypeId=EXTERNAL_SERVICE_SINK,
            ExternalService=readmodels_pb2.ExternalServiceSinkConfiguration(
                Service=external.service,
                Upsert=external.upsert,
                Remove=external.remove,
                Read=external.read,
                Replay=readmodels_pb2.ExternalServiceReplay.Value(
                    "Disallowed" if external.replay == ExternalServiceReplay.DISALLOWED else "Allowed"
                ),
                Then=[
                    readmodels_pb2.ExternalServiceSinkTarget(
                        Service=target.service, Upsert=target.upsert, Remove=target.remove, Read=target.read
                    )
                    for target in external.then
                ],
            ),
        )
    if descriptor.passive:
        return readmodels_pb2.SinkDefinition(TypeId=NO_SINK)
    # A non-empty configuration id makes protobuf-net on the kernel see a Guid rather than none.
    return readmodels_pb2.SinkDefinition(ConfigurationId=bcl_pb2.Guid(lo=1, hi=0), TypeId=sink_type)


def _non_passive_model_id(cls: type, operation: str) -> str:
    descriptor = read_model_descriptor_of(cls)
    if descriptor.passive:
        raise InvalidArtifactError(
            f"Cannot {operation} for passive read model '{descriptor.id}'; only reads by key are supported"
        )
    return descriptor.id


class ReadModels:
    """Registers read models with the kernel, reads instances, and streams changes."""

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
        self._streams: set[grpc.aio.Call] = set()
        self._reducer_sequences: dict[str, str] = {}
        self._passive_readers: dict[type, Callable[[str], Awaitable[object | None]]] = {}

    def _remember_reducer(self, cls: type, event_sequence_id: str) -> None:
        self._reducer_sequences[read_model_descriptor_of(cls).id] = event_sequence_id

    def _stop_streams(self) -> None:
        for call in self._streams:
            call.cancel()
        self._streams.clear()

    @contextmanager
    def _track_stream(self, call: grpc.aio.Call) -> Iterator[None]:
        self._streams.add(call)
        try:
            yield
        finally:
            self._streams.discard(call)
            call.cancel()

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
        sink = _sink_definition(cls, descriptor, sink_type)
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
        with read_model_query(
            self._event_store, self._namespace, descriptor.id, "get_instance_by_key", event_sequence_id
        ):
            if descriptor.passive:
                passive_reader = self._passive_readers.get(cls)
                if passive_reader is None:
                    raise InvalidArtifactError(
                        f"Register a reducer before reading passive read model '{descriptor.id}'"
                    )
                return cast("T | None", await passive_reader(str(key)))
            # This request leaves SessionId empty; a session read is not safe to retry.
            response = await _retry_read(
                self._connection,
                self._stub.GetInstanceByKey,
                readmodels_pb2.GetInstanceByKeyRequest(
                    EventStore=self._event_store,
                    Namespace=self._namespace,
                    ReadModelIdentifier=descriptor.id,
                    EventSequenceId=event_sequence_id,
                    ReadModelKey=str(key),
                ),
            )
            if not response.ReadModel or response.ReadModel == "null":
                return None
            data = load_json(response.ReadModel)
            if not data:
                return None
            return from_wire(cls, data)  # type: ignore[no-any-return]

    async def get_all_instances(
        self, cls: type[T], *, event_sequence_id: str = EVENT_LOG, event_count: int | None = None
    ) -> list[T]:
        """Get all instances, or rebuild their state from the first ``event_count`` events when given."""
        model_id = _non_passive_model_id(cls, "list instances")
        with read_model_query(self._event_store, self._namespace, model_id, "get_all_instances", event_sequence_id):
            response = await _retry_read(
                self._connection,
                self._stub.GetAllInstances,
                readmodels_pb2.GetAllInstancesRequest(
                    EventStore=self._event_store,
                    Namespace=self._namespace,
                    ReadModelIdentifier=model_id,
                    EventSequenceId=event_sequence_id,
                    EventCount=_UNLIMITED_EVENT_COUNT if event_count is None else event_count,
                ),
            )
            return [from_json(cls, instance) for instance in response.Instances]

    async def get_instances(self, cls: type[T], *, skip: int = 0, take: int = 50) -> list[T]:
        """Get a window of instances from the materialized sink, without replaying events."""
        model_id = _non_passive_model_id(cls, "list instances")
        if take <= 0:
            return []
        with read_model_query(self._event_store, self._namespace, model_id, "get_instances"):
            skip = max(0, skip)
            page, local_skip = divmod(skip, take)
            page_size = take
            if local_skip:
                # The kernel offsets by Page * PageSize; fetch a covering range for a non-aligned skip.
                page, page_size, local_skip = 0, min(_MAX_PAGE_SIZE, skip + take), skip
            stub = self._connection.stub(readmodels_pb2_grpc.MaterializedReadModelsStub)
            response = await _retry_read(
                self._connection,
                stub.GetInstances,
                readmodels_pb2.GetInstancesRequest(
                    EventStore=self._event_store,
                    Namespace=self._namespace,
                    ReadModel=model_id,
                    Page=page,
                    PageSize=page_size,
                ),
            )
            return [from_json(cls, instance) for instance in response.Instances[local_skip : local_skip + take]]

    @asynccontextmanager
    async def observe(
        self, cls: type[T], *, filter: Callable[[T], bool] | None = None, occurrence: str = ""
    ) -> AsyncIterator[AsyncIterator[list[T]]]:
        """Stream the initial materialized collection and updated collections, optionally filtered locally."""
        model_id = _non_passive_model_id(cls, "observe instances")
        stub = self._connection.stub(readmodels_pb2_grpc.MaterializedReadModelsStub)
        call: grpc.aio.UnaryStreamCall[readmodels_pb2.ObserveInstancesRequest, readmodels_pb2.ObserveInstancesResponse]
        call = stub.ObserveInstances(
            readmodels_pb2.ObserveInstancesRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModel=model_id,
                PageSize=_MAX_PAGE_SIZE,
                Occurrence=occurrence,
            )
        )

        async def collections() -> AsyncGenerator[list[T], None]:
            async for response in call:
                instances = [from_json(cls, instance) for instance in response.Instances]
                yield instances if filter is None else [instance for instance in instances if filter(instance)]

        with self._track_stream(call):
            async with aclosing(collections()) as updates:
                yield updates

    @asynccontextmanager
    async def watch(
        self, cls: type[T], *, event_sequence_id: str | None = None
    ) -> AsyncIterator[AsyncIterator[ReadModelChangeset[T]]]:
        """Wait for the kernel to subscribe, then stream live changesets without an initial collection."""
        model_id = _non_passive_model_id(cls, "watch changes")
        reducer_sequence = self._reducer_sequences.get(model_id)
        sequence = event_sequence_id if event_sequence_id is not None else (reducer_sequence or EVENT_LOG)
        call: grpc.aio.UnaryStreamCall[readmodels_pb2.WatchRequest, readmodels_pb2.ReadModelChangeset]
        call = self._stub.Watch(
            readmodels_pb2.WatchRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModelIdentifier=model_id,
                EventSequenceId=sequence,
            )
        )
        with self._track_stream(call):
            frames = call.__aiter__()
            pending = await _wait_for_subscription(frames)
            async with aclosing(
                _watch_changes(cls, frames, pending, is_reducer=reducer_sequence is not None)
            ) as updates:
                yield updates

    async def get_snapshots_by_key(
        self, cls: type[T], key: str, *, event_sequence_id: str = EVENT_LOG
    ) -> list[ReadModelSnapshot[T]]:
        """Replay a projection-backed instance, returning its snapshots by correlation group, oldest first."""
        model_id = _non_passive_model_id(cls, "get snapshots")
        with read_model_query(self._event_store, self._namespace, model_id, "get_snapshots_by_key", event_sequence_id):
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
                    correlation_id=from_bcl_guid(snapshot.CorrelationId)
                    if snapshot.HasField("CorrelationId")
                    else None,
                )
                for snapshot in response.Data
            ]

    def _snapshot_event(self, event: readmodelexplorer_pb2.Event) -> AppendedEvent:
        context = event_context_from_contract(event.Context, self._event_store, self._namespace)
        return AppendedEvent(context, deserialize_event(self._event_types, context.event_type.id, event.Content))


async def _wait_for_subscription(
    frames: AsyncIterator[readmodels_pb2.ReadModelChangeset],
) -> list[readmodels_pb2.ReadModelChangeset]:
    pending: list[readmodels_pb2.ReadModelChangeset] = []
    async for frame in frames:
        if frame.Subscribed:
            return pending
        # Changes from concurrent writers can arrive before the readiness frame.
        pending.append(frame)
    raise ChronicleConnectionError("Read model watch ended before the kernel confirmed the subscription")


async def _watch_changes(
    cls: type[T],
    frames: AsyncIterator[readmodels_pb2.ReadModelChangeset],
    pending: list[readmodels_pb2.ReadModelChangeset],
    *,
    is_reducer: bool,
) -> AsyncGenerator[ReadModelChangeset[T], None]:
    for frame in pending:
        yield _changeset(cls, frame, is_reducer=is_reducer)
    pending.clear()
    async for frame in frames:
        if not frame.Subscribed:
            yield _changeset(cls, frame, is_reducer=is_reducer)


def _changeset(cls: type[T], frame: readmodels_pb2.ReadModelChangeset, *, is_reducer: bool) -> ReadModelChangeset[T]:
    if frame.ChangeType == readmodels_pb2.Added:
        change_type = ReadModelChangeType.ADDED
    elif frame.ChangeType == readmodels_pb2.Removed:
        change_type = ReadModelChangeType.REMOVED
    else:
        change_type = ReadModelChangeType.MODIFIED
    payload = "" if is_reducer and frame.Removed else frame.ReadModel
    instance = from_json(cls, payload) if payload else None
    return ReadModelChangeset(
        namespace=frame.Namespace,
        model_key=frame.ModelKey,
        instance=instance,
        removed=frame.Removed,
        change_type=change_type,
        event_sequence_number=frame.EventSequenceNumber,
        occurred=parse_datetime(frame.Occurred.Value),
        correlation_id=from_bcl_guid(frame.CorrelationId) if frame.HasField("CorrelationId") else None,
    )
