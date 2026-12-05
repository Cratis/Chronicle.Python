# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Read models: the state reducers and projections build from events, and reading it back."""

from __future__ import annotations

import enum
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar, overload

from cratis_chronicle_contracts import readmodels_pb2, readmodels_pb2_grpc
from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from .connection import ChronicleConnection
from .event_sequences import EVENT_LOG
from .schemas import json_schema_text
from .serialization import deserialize

__all__ = ["ReadModelDescriptor", "ReadModelObserverType", "ReadModels", "read_model", "read_model_descriptor_of"]

C = TypeVar("C", bound=type)
T = TypeVar("T")
_ATTRIBUTE = "__chronicle_read_model__"

MONGODB_SINK = "MongoDB"
NO_SINK = "None"


@dataclass(frozen=True, slots=True)
class ReadModelDescriptor:
    """How a read model class is known to the kernel."""

    id: str
    container_name: str
    display_name: str


class ReadModelObserverType(enum.IntEnum):
    """What produces a read model."""

    NOT_SET = 0
    REDUCER = 1
    PROJECTION = 2


@overload
def read_model(cls: C, /) -> C: ...


@overload
def read_model(
    *, id: str | None = None, container_name: str | None = None, display_name: str | None = None
) -> Callable[[C], C]: ...


def read_model(
    cls: C | None = None,
    /,
    *,
    id: str | None = None,
    container_name: str | None = None,
    display_name: str | None = None,
) -> C | Callable[[C], C]:
    """Optionally name a read model class. Without it the id, container and display name are the class name."""

    def decorate(target: C) -> C:
        identifier = id or target.__name__
        setattr(
            target,
            _ATTRIBUTE,
            ReadModelDescriptor(identifier, container_name or identifier, display_name or target.__name__),
        )
        return target

    return decorate(cls) if cls is not None else decorate


def read_model_descriptor_of(cls: type) -> ReadModelDescriptor:
    """The :class:`ReadModelDescriptor` of a read model class, decorated or not."""
    descriptor = cls.__dict__.get(_ATTRIBUTE)
    return descriptor if descriptor is not None else ReadModelDescriptor(cls.__name__, cls.__name__, cls.__name__)


class ReadModels:
    """Registers read models with the kernel and reads instances back."""

    def __init__(self, connection: ChronicleConnection, event_store: str, namespace: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace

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
        definition = readmodels_pb2.ReadModelDefinition(
            Type=readmodels_pb2.ReadModelType(Identifier=descriptor.id),
            ContainerName=descriptor.container_name,
            DisplayName=descriptor.display_name,
            # A non-empty configuration id makes protobuf-net on the kernel see a Guid rather than none.
            Sink=readmodels_pb2.SinkDefinition(ConfigurationId=bcl_pb2.Guid(lo=1, hi=0), TypeId=sink_type),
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
        """The read model instance for a key, typically an event source id, or ``None`` when there is none."""
        response = await self._stub.GetInstanceByKey(
            readmodels_pb2.GetInstanceByKeyRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                ReadModelIdentifier=read_model_descriptor_of(cls).id,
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
