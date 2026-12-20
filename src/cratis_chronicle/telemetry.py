# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Public OpenTelemetry names for the Chronicle client."""


class WellKnownTelemetryNames:
    """The names emitted by the Chronicle OpenTelemetry instrumentation scope."""

    SCOPE = "Cratis.Chronicle.Client"

    # Spans
    APPEND = "cratis.chronicle.client.event_sequence.append"
    APPEND_MANY = "cratis.chronicle.client.event_sequence.append_many"
    REACTOR_HANDLE = "cratis.chronicle.client.reactor.handle"
    REDUCER_HANDLE = "cratis.chronicle.client.reducer.handle"
    READ_MODEL_QUERY = "cratis.chronicle.client.read_model.query"

    # Instruments
    EVENTS_APPENDED = "cratis.chronicle.event_sequence.appended"
    BATCH_APPENDS = "cratis.chronicle.event_sequence.batch_appends"
    APPEND_DURATION = "cratis.chronicle.event_sequence.append_duration"
    APPEND_MANY_DURATION = "cratis.chronicle.event_sequence.append_many_duration"
    CONSTRAINT_VIOLATIONS = "cratis.chronicle.event_sequence.constraint_violations"
    APPEND_ERRORS = "cratis.chronicle.event_sequence.append_errors"
    OBSERVER_HANDLE_DURATION = "cratis.chronicle.observer.handle_duration"
    READ_MODEL_QUERY_DURATION = "cratis.chronicle.read_model.query_duration"

    # Attributes and events
    CORRELATION_ID = "cratis.correlation_id"
    EVENT_STORE = "cratis.event_store.name"
    NAMESPACE = "cratis.event_store.namespace"
    EVENT_SEQUENCE_ID = "cratis.event_sequence.id"
    SEQUENCE_NUMBER = "cratis.event_sequence.number"
    EVENT_TYPE_ID = "cratis.event_type.id"
    EVENT_TYPE_GENERATION = "cratis.event_type.generation"
    EVENT_SOURCE_TYPE = "cratis.event_source.type"
    EVENT_COUNT = "cratis.event.count"
    OBSERVER_ID = "cratis.observer.id"
    OBSERVER_TYPE = "cratis.observer.type"
    REPLAY = "cratis.replay"
    READ_MODEL_ID = "cratis.chronicle.read_model.id"
    READ_MODEL_OPERATION = "cratis.chronicle.read_model.operation"
    APPEND_OUTCOME = "cratis.chronicle.event_sequence.outcome"
    OBSERVER_OUTCOME = "cratis.chronicle.observer.outcome"
    QUERY_OUTCOME = "cratis.chronicle.read_model.outcome"
    ERROR_TYPE = "error.type"
    EXCEPTION_TYPE = "exception.type"
    EXCEPTION_EVENT = "exception"
    OUTCOME_EVENT = "outcome"
