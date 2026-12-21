# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""OpenTelemetry API instrumentation for client operations."""

from asyncio import CancelledError
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from os import getenv
from time import perf_counter
from uuid import UUID

from opentelemetry import baggage, context, metrics, trace
from opentelemetry.util.types import AttributeValue

from ._version import CLIENT_VERSION
from .correlation import _scoped_correlation_id
from .events import EventContext, EventObservationState
from .telemetry import WellKnownTelemetryNames as names

Attributes = dict[str, AttributeValue]

_METRIC_ROUTING_LABELS_OPTION = "CRATIS_CHRONICLE_INCLUDE_METRIC_ROUTING_LABELS"


@dataclass(frozen=True, slots=True)
class OperationSignal:
    name: str
    kind: trace.SpanKind
    outcome_key: str
    duration: metrics.Histogram


class Instrumentation:
    def __init__(
        self, tracer_provider: trace.TracerProvider | None = None, meter_provider: metrics.MeterProvider | None = None
    ) -> None:
        self._include_metric_routing_labels = getenv(_METRIC_ROUTING_LABELS_OPTION, "").lower() == "true"
        self.tracer = trace.get_tracer(names.SCOPE, CLIENT_VERSION, tracer_provider=tracer_provider)
        meter = metrics.get_meter(names.SCOPE, CLIENT_VERSION, meter_provider=meter_provider)
        self.events_appended = meter.create_counter(
            names.EVENTS_APPENDED, "{event}", "Events committed to an event sequence."
        )
        self.batch_appends = meter.create_counter(
            names.BATCH_APPENDS, "{operation}", "Batch append operations attempted."
        )
        self.constraint_violations = meter.create_counter(
            names.CONSTRAINT_VIOLATIONS, "{violation}", "Constraint violations returned by event appends."
        )
        self.append_errors = meter.create_counter(
            names.APPEND_ERRORS, "{error}", "Errors encountered during event appends."
        )
        self.append = OperationSignal(
            names.APPEND,
            trace.SpanKind.CLIENT,
            names.APPEND_OUTCOME,
            meter.create_histogram(names.APPEND_DURATION, "s", "Duration of single event append operations."),
        )
        self.append_many = OperationSignal(
            names.APPEND_MANY,
            trace.SpanKind.CLIENT,
            names.APPEND_OUTCOME,
            meter.create_histogram(names.APPEND_MANY_DURATION, "s", "Duration of batch append operations."),
        )
        observer_duration = meter.create_histogram(
            names.OBSERVER_HANDLE_DURATION, "s", "Duration of observer handling."
        )
        self.reactor = OperationSignal(
            names.REACTOR_HANDLE, trace.SpanKind.CONSUMER, names.OBSERVER_OUTCOME, observer_duration
        )
        self.reducer = OperationSignal(
            names.REDUCER_HANDLE, trace.SpanKind.CONSUMER, names.OBSERVER_OUTCOME, observer_duration
        )
        self.query = OperationSignal(
            names.READ_MODEL_QUERY,
            trace.SpanKind.CLIENT,
            names.QUERY_OUTCOME,
            meter.create_histogram(names.READ_MODEL_QUERY_DURATION, "s", "Duration of read model queries."),
        )

    def metric_dimensions(self, dimensions: Attributes) -> Attributes:
        if self._include_metric_routing_labels:
            return dimensions
        return {key: value for key, value in dimensions.items() if key not in (names.EVENT_STORE, names.NAMESPACE)}


instruments = Instrumentation()


def routing_attributes(event_store: str, namespace: str, event_sequence_id: str | None = None) -> Attributes:
    attributes: Attributes = {names.EVENT_STORE: event_store, names.NAMESPACE: namespace}
    if event_sequence_id is not None:
        attributes[names.EVENT_SEQUENCE_ID] = event_sequence_id
    return attributes


def telemetry_correlation_id() -> str | None:
    value = baggage.get_baggage(names.CORRELATION_ID)
    if isinstance(value, str):
        try:
            return str(UUID(value))
        except ValueError:
            pass
    scoped = _scoped_correlation_id()
    return str(scoped) if scoped is not None else None


class Operation:
    def __init__(self, span: trace.Span) -> None:
        self.span = span
        self.outcome = "success"

    def reject(self, outcome: str, error_type: str | None = None) -> None:
        self.outcome = outcome
        self.span.set_status(trace.StatusCode.ERROR)
        self.span.set_attribute(names.ERROR_TYPE, error_type or outcome)


@contextmanager
def operation(
    signal: OperationSignal,
    attributes: Attributes,
    dimensions: Attributes,
    correlation_id: str | None,
) -> Iterator[Operation]:
    parent = context.Context() if signal.kind is trace.SpanKind.CONSUMER else context.get_current()
    if correlation_id is not None:
        attributes = {**attributes, names.CORRELATION_ID: correlation_id}
        parent = baggage.set_baggage(names.CORRELATION_ID, correlation_id, context=parent)
    started = perf_counter()
    token = context.attach(parent)
    try:
        with instruments.tracer.start_as_current_span(
            signal.name,
            context=parent,
            kind=signal.kind,
            attributes=attributes,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            observed = Operation(span)
            try:
                yield observed
            except CancelledError:
                observed.outcome = "cancelled"
                raise
            except Exception as error:
                error_type = type(error).__qualname__
                observed.reject("error", error_type)
                span.add_event(names.EXCEPTION_EVENT, {names.EXCEPTION_TYPE: error_type})
                raise
            finally:
                outcome = {signal.outcome_key: observed.outcome}
                span.set_attribute(signal.outcome_key, observed.outcome)
                span.add_event(names.OUTCOME_EVENT, outcome)
                signal.duration.record(perf_counter() - started, {**dimensions, **outcome})
    finally:
        context.detach(token)


@contextmanager
def observer_handling(
    observer_type: str, observer_id: str, event_sequence_id: str, event: EventContext
) -> Iterator[None]:
    dimensions = {
        **routing_attributes(event.event_store, event.namespace, event_sequence_id),
        names.OBSERVER_ID: observer_id,
        names.OBSERVER_TYPE: observer_type,
    }
    attributes: Attributes = {
        **dimensions,
        names.EVENT_TYPE_ID: event.event_type.id,
        names.EVENT_TYPE_GENERATION: event.event_type.generation,
        names.SEQUENCE_NUMBER: event.sequence_number,
        names.REPLAY: event.observation_state == EventObservationState.REPLAY,
    }
    if event.event_source_type:
        attributes[names.EVENT_SOURCE_TYPE] = event.event_source_type
    with operation(
        instruments.reactor if observer_type == "reactor" else instruments.reducer,
        attributes,
        instruments.metric_dimensions(dimensions),
        correlation_id=str(event.correlation_id) if event.correlation_id is not None else None,
    ):
        yield


@contextmanager
def read_model_query(
    event_store: str, namespace: str, model_id: str, query: str, event_sequence_id: str | None = None
) -> Iterator[None]:
    attributes = {
        **routing_attributes(event_store, namespace, event_sequence_id),
        names.READ_MODEL_ID: model_id,
        names.READ_MODEL_OPERATION: query,
    }
    with operation(
        instruments.query, attributes, instruments.metric_dimensions(attributes), telemetry_correlation_id()
    ):
        yield
