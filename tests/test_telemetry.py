# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import grpc
import pytest
from cratis_chronicle_contracts import (
    observation_reactors_pb2,
    observation_reducers_pb2,
    readmodels_pb2,
    sequences_pb2,
)
from opentelemetry import trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader, Metric
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from cratis_chronicle import EventSequence, __version__, correlation, event_type, reactor, read_model, reducer
from cratis_chronicle._telemetry import Instrumentation
from cratis_chronicle._wire import to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection, ConnectionLifecycle
from cratis_chronicle.event_types import EventTypes
from cratis_chronicle.reactors import Reactors
from cratis_chronicle.read_models import ReadModels
from cratis_chronicle.reducers import Reducers

_SCOPE = "Cratis.Chronicle.Client"
_CORRELATION_ID = UUID(int=42)
_SOURCE_ID = "private-source"
_PAYLOAD = "private-payload"
_FAILURE = "private-user-exception-message"
_ROUTING_LABELS = {"cratis.event_store.name": "warehouse", "cratis.event_store.namespace": "testing"}
_ROUTING_LABELS_OPTION = "CRATIS_CHRONICLE_INCLUDE_METRIC_ROUTING_LABELS"


@event_type(id="item-added", generation=2)
@dataclass
class ItemAdded:
    value: str


@read_model(id="item-count")
@dataclass
class ItemCount:
    count: int


@dataclass
class Signals:
    spans: InMemorySpanExporter
    reader: InMemoryMetricReader
    routing_labels: dict[str, str]

    def metrics(self) -> dict[str, Metric]:
        data = self.reader.get_metrics_data()
        assert data is not None
        for resource_metrics in data.resource_metrics:
            for scope_metrics in resource_metrics.scope_metrics:
                if scope_metrics.scope.name == _SCOPE:
                    assert scope_metrics.scope.version == __version__
                    return {metric.name: metric for metric in scope_metrics.metrics}
        pytest.fail("no Chronicle metrics")


@pytest.fixture
def signals(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[Signals]:
    if getattr(request, "param", False):
        monkeypatch.setenv(_ROUTING_LABELS_OPTION, "true")
        routing_labels = _ROUTING_LABELS
    else:
        monkeypatch.delenv(_ROUTING_LABELS_OPTION, raising=False)
        routing_labels = {}
    spans = InMemorySpanExporter()
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    reader = InMemoryMetricReader()
    meter_provider = MeterProvider(metric_readers=(reader,))
    monkeypatch.setattr("cratis_chronicle._telemetry.instruments", Instrumentation(tracer_provider, meter_provider))
    try:
        yield Signals(spans, reader, routing_labels)
    finally:
        meter_provider.shutdown()
        tracer_provider.shutdown()


@pytest.fixture
def connection() -> Mock:
    connection = Mock(spec=ChronicleConnection, lifecycle=ConnectionLifecycle(), _channel=Mock())
    connection.lifecycle.mark_connected("connected")
    return connection


@pytest.fixture
def event_log(connection: Mock) -> EventSequence:
    return EventSequence(connection, EventTypes(connection, "warehouse"), "warehouse", "testing", "inbound")


@pytest.mark.parametrize("signals", [False, True], ids=["default-labels", "routing-labels"], indirect=True)
@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
async def test_append_emits_trace_and_metrics(
    connection: Mock, event_log: EventSequence, signals: Signals, batch: bool
) -> None:
    active: list[trace.SpanContext] = []

    async def append(_request: Any) -> Any:
        active.append(trace.get_current_span().get_span_context())
        if batch:
            return sequences_pb2.CommandResult_AppendManyResponse(
                IsAuthorized=True, Response=sequences_pb2.AppendManyResponse(SequenceNumbers=[7, 8])
            )
        return sequences_pb2.CommandResult_AppendResponse(
            IsAuthorized=True, Response=sequences_pb2.AppendResponse(SequenceNumber=7)
        )

    connection.stub.return_value = Mock(Append=AsyncMock(side_effect=append), AppendMany=AsyncMock(side_effect=append))
    with correlation(_CORRELATION_ID):
        if batch:
            await event_log.append_many(_SOURCE_ID, [ItemAdded(_PAYLOAD), ItemAdded(_PAYLOAD)])
        else:
            await event_log.append(_SOURCE_ID, ItemAdded(_PAYLOAD), event_source_type="inventory")

    (span,) = signals.spans.get_finished_spans()
    operation = "append_many" if batch else "append"
    assert span.name == f"cratis.chronicle.client.event_sequence.{operation}"
    assert span.kind == trace.SpanKind.CLIENT
    assert span.context == active[0]
    assert span.instrumentation_scope is not None
    assert (span.instrumentation_scope.name, span.instrumentation_scope.version) == (_SCOPE, __version__)
    assert span.attributes is not None
    dimensions = {"cratis.event_sequence.id": "inbound"}
    expected = {
        **_ROUTING_LABELS,
        **dimensions,
        "cratis.correlation_id": str(_CORRELATION_ID),
        "cratis.event.count": 2 if batch else 1,
        "cratis.chronicle.event_sequence.outcome": "success",
    }
    if not batch:
        expected.update(
            {
                "cratis.event_type.id": "item-added",
                "cratis.event_type.generation": 2,
                "cratis.event_source.type": "inventory",
                "cratis.event_sequence.number": 7,
            }
        )
        dimensions["cratis.event_type.id"] = "item-added"
    assert span.attributes == expected
    instruments = signals.metrics()
    appended = instruments["cratis.chronicle.event_sequence.appended"]
    (events,) = appended.data.data_points
    assert appended.unit == "{event}"
    assert events.value == (2 if batch else 1)
    metric_labels = {**signals.routing_labels, **dimensions}
    assert events.attributes == metric_labels
    duration = instruments[f"cratis.chronicle.event_sequence.{operation}_duration"]
    (sample,) = duration.data.data_points
    assert duration.unit == "s" and sample.count == 1
    assert sample.attributes == {**metric_labels, "cratis.chronicle.event_sequence.outcome": "success"}
    if batch:
        (batches,) = instruments["cratis.chronicle.event_sequence.batch_appends"].data.data_points
        assert batches.value == 1
        assert batches.attributes == metric_labels


@pytest.mark.parametrize("exception", [False, True], ids=["rejected", "exception"])
async def test_append_failure_is_recorded_without_sensitive_details(
    connection: Mock, event_log: EventSequence, signals: Signals, exception: bool
) -> None:
    connection.stub.return_value = Mock(
        Append=AsyncMock(
            side_effect=ValueError(_FAILURE) if exception else None,
            return_value=sequences_pb2.CommandResult_AppendResponse(
                IsAuthorized=True,
                Response=sequences_pb2.AppendResponse(
                    ConstraintViolations=[sequences_pb2.ConstraintViolation(Message=_FAILURE)]
                ),
            ),
        )
    )
    if exception:
        with pytest.raises(ValueError):
            await event_log.append(_SOURCE_ID, ItemAdded(_PAYLOAD))
    else:
        assert not (await event_log.append(_SOURCE_ID, ItemAdded(_PAYLOAD))).is_success

    (span,) = signals.spans.get_finished_spans()
    assert span.status.status_code == trace.StatusCode.ERROR
    assert span.status.description is None
    assert span.attributes is not None
    assert span.attributes["error.type"] == ("ValueError" if exception else "rejected")
    assert [(event.name, dict(event.attributes or {})) for event in span.events] == (
        [
            ("exception", {"exception.type": "ValueError"}),
            ("outcome", {"cratis.chronicle.event_sequence.outcome": "error"}),
        ]
        if exception
        else [("outcome", {"cratis.chronicle.event_sequence.outcome": "rejected"})]
    )
    instruments = signals.metrics()
    assert "cratis.chronicle.event_sequence.appended" not in instruments
    metric = "append_errors" if exception else "constraint_violations"
    (point,) = instruments[f"cratis.chronicle.event_sequence.{metric}"].data.data_points
    assert point.value == 1
    assert point.attributes == {"cratis.event_sequence.id": "inbound", "cratis.event_type.id": "item-added"}


@pytest.mark.parametrize("is_reducer", [False, True], ids=["reactor", "reducer"])
async def test_observer_handling_records_delivery_scope_and_sanitizes_failure(
    monkeypatch: pytest.MonkeyPatch, connection: Mock, signals: Signals, is_reducer: bool
) -> None:
    ready: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
    active: list[trace.SpanContext] = []

    async def capture(_name: str, _lifecycle: Any, _open: Any, _registration: Any, handle: Any) -> None:
        ready.set_result(handle)
        await asyncio.Future()

    @reactor(id="index-items", event_sequence="inbound")
    class IndexItems:
        def added(self, event: ItemAdded) -> None:
            active.append(trace.get_current_span().get_span_context())

    @reducer(ItemCount, id="index-items", event_sequence="inbound")
    class CountItems:
        def added(self, event: ItemAdded, state: ItemCount | None) -> ItemCount:
            active.append(trace.get_current_span().get_span_context())
            raise ValueError(_FAILURE)

    event_types = EventTypes(connection, "warehouse")
    observers: Reactors | Reducers
    kind = "reducer" if is_reducer else "reactor"
    monkeypatch.setattr(f"cratis_chronicle.{kind}s.keep_observing", capture)
    if is_reducer:
        contracts = observation_reducers_pb2
        observers = Reducers(
            connection, event_types, Mock(spec=ReadModels, register=AsyncMock()), "warehouse", "testing"
        )
        await observers.register(CountItems())
        delivery = contracts.ReduceOperationMessage
    else:
        contracts = observation_reactors_pb2
        observers = Reactors(connection, event_types, "warehouse", "testing")
        await observers.register(IndexItems())
        delivery = contracts.EventsToObserve
    try:
        handle = await asyncio.wait_for(ready, 2)
        result = await handle(
            delivery(
                Partition=_SOURCE_ID,
                Events=[
                    contracts.AppendedEvent(
                        Context=contracts.EventContext(
                            EventType=contracts.EventType(Id="item-added", Generation=2),
                            EventSourceId=_SOURCE_ID,
                            SequenceNumber=7,
                            CorrelationId=to_bcl_guid(_CORRELATION_ID),
                            ObservationState=contracts.Replay,
                        ),
                        Content='{"value":"private-payload"}',
                    )
                ],
            )
        )
        assert result.Content.Value1.State == (contracts.Failed if is_reducer else contracts.Success)
    finally:
        await observers.stop()

    (span,) = signals.spans.get_finished_spans()
    assert span.name == f"cratis.chronicle.client.{kind}.handle"
    assert span.kind == trace.SpanKind.CONSUMER and span.parent is None
    assert span.context == active[0]
    assert span.status.status_code == (trace.StatusCode.ERROR if is_reducer else trace.StatusCode.UNSET)
    assert span.status.description is None
    assert span.attributes is not None
    outcome = "error" if is_reducer else "success"
    dimensions = {
        "cratis.event_sequence.id": "inbound",
        "cratis.observer.id": "index-items",
        "cratis.observer.type": kind,
        "cratis.chronicle.observer.outcome": outcome,
    }
    assert span.attributes == {
        **_ROUTING_LABELS,
        **dimensions,
        "cratis.event_type.id": "item-added",
        "cratis.event_type.generation": 2,
        "cratis.event_sequence.number": 7,
        "cratis.correlation_id": str(_CORRELATION_ID),
        "cratis.replay": True,
        **({"error.type": "ValueError"} if is_reducer else {}),
    }
    assert [(event.name, dict(event.attributes or {})) for event in span.events] == [
        *([("exception", {"exception.type": "ValueError"})] if is_reducer else []),
        ("outcome", {"cratis.chronicle.observer.outcome": outcome}),
    ]
    duration = signals.metrics()["cratis.chronicle.observer.handle_duration"]
    (sample,) = duration.data.data_points
    assert duration.unit == "s" and sample.count == 1 and sample.attributes == dimensions


async def test_read_model_query_emits_one_successful_span_and_duration_after_retry(
    connection: Mock, signals: Signals, monkeypatch: pytest.MonkeyPatch
) -> None:
    unavailable = grpc.aio.AioRpcError(
        grpc.StatusCode.UNAVAILABLE, grpc.aio.Metadata(), grpc.aio.Metadata(("retry-after", "1"))
    )
    rpc = AsyncMock(side_effect=[unavailable, readmodels_pb2.GetInstanceByKeyResponse(ReadModel='{"count":3}')])
    connection.stub.return_value = Mock(GetInstanceByKey=rpc)
    sleep = AsyncMock()
    monkeypatch.setattr("cratis_chronicle._read_retry.sleep", sleep)
    monkeypatch.setattr("cratis_chronicle._read_retry.uniform", lambda lower, _upper: lower)

    read_models = ReadModels(connection, "warehouse", "testing")
    assert await read_models.get_instance_by_key(ItemCount, _SOURCE_ID) == ItemCount(3)
    assert rpc.await_count == 2
    sleep.assert_awaited_once_with(1.0)

    (span,) = signals.spans.get_finished_spans()
    assert span.name == "cratis.chronicle.client.read_model.query"
    assert span.kind == trace.SpanKind.CLIENT
    dimensions = {
        "cratis.event_sequence.id": "event-log",
        "cratis.chronicle.read_model.id": "item-count",
        "cratis.chronicle.read_model.operation": "get_instance_by_key",
        "cratis.chronicle.read_model.outcome": "success",
    }
    assert span.attributes == {**_ROUTING_LABELS, **dimensions}
    duration = signals.metrics()["cratis.chronicle.read_model.query_duration"]
    (sample,) = duration.data.data_points
    assert duration.unit == "s" and sample.count == 1 and sample.attributes == dimensions


async def test_append_does_not_retry_unavailable(connection: Mock, event_log: EventSequence) -> None:
    error = grpc.aio.AioRpcError(grpc.StatusCode.UNAVAILABLE, grpc.aio.Metadata(), grpc.aio.Metadata())
    append = AsyncMock(side_effect=error)
    connection.stub.return_value = Mock(Append=append)

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await event_log.append(_SOURCE_ID, ItemAdded(_PAYLOAD))

    assert raised.value is error
    append.assert_awaited_once()


async def test_append_is_a_noop_for_telemetry_without_an_sdk(connection: Mock, event_log: EventSequence) -> None:
    async def append(_request: Any) -> Any:
        assert not trace.get_current_span().is_recording()
        return sequences_pb2.CommandResult_AppendResponse(
            IsAuthorized=True, Response=sequences_pb2.AppendResponse(SequenceNumber=7)
        )

    connection.stub.return_value = Mock(Append=AsyncMock(side_effect=append))
    assert (await event_log.append(_SOURCE_ID, ItemAdded(_PAYLOAD))).sequence_number == 7
