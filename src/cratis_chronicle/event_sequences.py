# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Appending events to, and reading them from, event sequences such as the event log."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import IntEnum
from functools import partial
from typing import Any, Protocol, TypeVar

from cratis_chronicle_contracts import sequences_pb2, sequences_pb2_grpc

from . import _telemetry
from ._wire import (
    ensure_command_succeeded,
    ensure_query_succeeded,
    format_datetime,
    from_bcl_guid,
    parse_datetime,
    to_bcl_guid,
)
from .branches import Branch, Branches, BranchesNotSupportedError, BranchLease, BranchReference
from .connection import ChronicleConnection
from .correlation import current_causation, current_correlation_id, current_identity
from .errors import ChronicleError
from .event_sources import ConcurrencyDimensions, EventSources, Routed
from .event_sources.routing import EventSourceReference, Route, resolve_append_route, resolve_routed_event
from .event_types import EventTypes
from .events import (
    AppendedEvent,
    Causation,
    EventContext,
    EventObservationState,
    EventType,
    Identity,
    event_type_of,
)
from .scheduled_appends import (
    CancelResult,
    ScheduledAppend,
    ScheduledAppendState,
    ScheduledEvent,
    ScheduleResult,
    cancel_result,
    require_append_with_schedules,
    require_scheduled_appends,
    schedule_result,
    scheduled_append,
    state_filter,
)
from .serialization import from_wire, load_json, to_json
from .tags import NamedTag, _tags_of
from .telemetry import WellKnownTelemetryNames as _names

__all__ = [
    "EVENT_LOG",
    "AppendFailedError",
    "AppendManyResult",
    "AppendOutcome",
    "AppendResult",
    "ConcurrencyScope",
    "ConcurrencyViolation",
    "ConstraintViolation",
    "EventLog",
    "EventSequence",
    "EventSequenceNumber",
    "IdempotencyConflictReason",
    "IdempotencyKeyConflict",
]

EVENT_LOG = "event-log"
"""The id of the event log, the default event sequence of every event store."""


class EventSequenceNumber:
    """Well-known sequence numbers. Sequence numbers are plain ``int`` values starting at :attr:`FIRST`."""

    FIRST = 0
    UNAVAILABLE = 2**64 - 1
    """No sequence number, for example the tail of an empty sequence. Also disables a concurrency check."""
    MAX = 2**64 - 3


@dataclass(frozen=True, slots=True)
class ConcurrencyScope:
    """The optimistic concurrency check for an append.

    The append is refused with a :class:`ConcurrencyViolation` when an event matching the scope was appended after
    ``sequence_number``, typically the tail the caller read before deciding to append. Narrow the scope with the event
    source, stream or event types; ``expects_no_matching_event`` requires that nothing matching the scope exists yet.
    """

    sequence_number: int = EventSequenceNumber.UNAVAILABLE
    event_source_id: bool = True
    event_source_type: str | None = None
    event_stream_type: str | None = None
    event_stream_id: str | None = None
    event_types: tuple[type, ...] = ()
    expects_no_matching_event: bool = False

    def _to_contract(self) -> sequences_pb2.ConcurrencyScope:
        return sequences_pb2.ConcurrencyScope(
            SequenceNumber=self.sequence_number,
            EventSourceId=self.event_source_id,
            EventSourceType=self.event_source_type or "",
            EventStreamType=self.event_stream_type or "",
            EventStreamId=self.event_stream_id or "",
            EventTypes=[_event_type_contract(event_type_of(cls)) for cls in self.event_types],
            ExpectsNoMatchingEvent=self.expects_no_matching_event,
        )


_NO_CONCURRENCY = sequences_pb2.ConcurrencyScope(SequenceNumber=EventSequenceNumber.UNAVAILABLE)
_DEFAULT_STREAM_TYPE = "All"
_DEFAULT_STREAM_ID = "Default"


@dataclass(frozen=True, slots=True)
class ConstraintViolation:
    """An append broke a constraint, for example a unique value."""

    event_type_id: str
    sequence_number: int
    constraint_name: str
    message: str
    details: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConcurrencyViolation:
    """An append's :class:`ConcurrencyScope` no longer held."""

    event_source_id: str
    expected_sequence_number: int
    actual_sequence_number: int


class AppendOutcome(IntEnum):
    """Whether an append committed a new event or settled a key that was already used.

    ``UNKNOWN`` is an outcome this client does not recognize, reported by a newer kernel. The event may have been
    committed; the sequence number is still reported.
    """

    UNKNOWN = -1
    COMMITTED = 0
    ALREADY_APPENDED = 1
    ALREADY_APPENDED_AFTER_ERASURE = 2


class IdempotencyConflictReason(IntEnum):
    """Why the stored event did not match the requested keyed append."""

    CONTENT = 0
    GENERATION = 1
    UNVERIFIABLE = 2


@dataclass(frozen=True, slots=True)
class IdempotencyKeyConflict:
    """Details of a key the kernel refused because it already identifies a different event."""

    key: str
    existing_sequence_number: int
    stored_event_type_id: str
    stored_event_type_generation: int
    requested_generation: int
    reason: IdempotencyConflictReason


@dataclass(frozen=True, slots=True)
class AppendResult:
    """The outcome of appending one event."""

    correlation_id: uuid.UUID
    sequence_number: int
    constraint_violations: tuple[ConstraintViolation, ...] = ()
    concurrency_violations: tuple[ConcurrencyViolation, ...] = ()
    errors: tuple[str, ...] = ()
    outcome: AppendOutcome = AppendOutcome.COMMITTED
    idempotency_conflicts: tuple[IdempotencyKeyConflict, ...] = ()

    @property
    def is_success(self) -> bool:
        """Whether the append succeeded, including when the event was already appended."""
        return not any(
            (self.constraint_violations, self.concurrency_violations, self.errors, self.idempotency_conflicts)
        )

    def raise_if_failed(self) -> AppendResult:
        """Raise :class:`AppendFailedError` unless the append succeeded; returns ``self`` for chaining."""
        if not self.is_success:
            raise AppendFailedError(self)
        return self


@dataclass(frozen=True, slots=True)
class AppendManyResult:
    """The outcome of appending several events in one transaction."""

    correlation_id: uuid.UUID
    sequence_numbers: tuple[int, ...]
    constraint_violations: tuple[ConstraintViolation, ...] = ()
    concurrency_violations: tuple[ConcurrencyViolation, ...] = ()
    errors: tuple[str, ...] = ()
    outcomes: tuple[AppendOutcome, ...] = ()
    """Outcomes in request order for a keyed batch; empty for an unkeyed batch."""
    idempotency_conflicts: tuple[IdempotencyKeyConflict, ...] = ()
    schedules: tuple[ScheduleResult, ...] = ()
    """What happened to each scheduled append the append carried, in order; empty when it carried none."""

    @property
    def is_success(self) -> bool:
        """Whether the append succeeded, including events that were already appended."""
        return not any(
            (self.constraint_violations, self.concurrency_violations, self.errors, self.idempotency_conflicts)
        )

    def raise_if_failed(self) -> AppendManyResult:
        """Raise :class:`AppendFailedError` unless the append succeeded; returns ``self`` for chaining."""
        if not self.is_success:
            raise AppendFailedError(self)
        return self


class AppendFailedError(ChronicleError):
    """An append was refused by a constraint, a concurrency check, a key conflict or an error."""

    def __init__(self, result: AppendResult | AppendManyResult) -> None:
        self.result = result
        reasons = [violation.message for violation in result.constraint_violations]
        reasons += [
            f"concurrency violation for '{violation.event_source_id}' (expected {violation.expected_sequence_number}, "
            f"was {violation.actual_sequence_number})"
            for violation in result.concurrency_violations
        ]
        reasons += list(result.errors)
        if not reasons and result.idempotency_conflicts:
            reasons.append("idempotency key conflict")
        super().__init__(f"The append failed: {'; '.join(reasons)}")


def _event_type_contract(descriptor: EventType) -> sequences_pb2.EventType:
    return sequences_pb2.EventType(Id=descriptor.id, Generation=descriptor.generation, Tombstone=descriptor.tombstone)


def _causation_contract(link: Causation) -> sequences_pb2.Causation:
    return sequences_pb2.Causation(
        Occurred=sequences_pb2.SerializableDateTimeOffset(Value=format_datetime(link.occurred)),
        Type=link.type,
        Properties=link.properties,
    )


def _identity_contract(identity: Identity) -> sequences_pb2.Identity:
    contract = sequences_pb2.Identity(Subject=identity.subject, Name=identity.name, UserName=identity.user_name)
    if identity.on_behalf_of is not None:
        contract.OnBehalfOf.CopyFrom(_identity_contract(identity.on_behalf_of))
    return contract


class _IdentityContract(Protocol):
    Subject: str
    Name: str
    UserName: str

    def HasField(self, name: str) -> bool: ...  # noqa: N802 - protobuf API

    @property
    def OnBehalfOf(self) -> Any: ...  # noqa: N802 - generated contract naming


def identity_from_contract(contract: _IdentityContract) -> Identity:
    on_behalf_of = identity_from_contract(contract.OnBehalfOf) if contract.HasField("OnBehalfOf") else None
    return Identity(contract.Subject, contract.Name, contract.UserName, on_behalf_of)


def event_context_from_contract(contract: Any, event_store: str = "", namespace: str = "") -> EventContext:
    """Convert the ``EventContext`` message of any service into an :class:`EventContext`."""
    correlation_id = from_bcl_guid(contract.CorrelationId) if contract.HasField("CorrelationId") else None
    return EventContext(
        event_type=EventType(contract.EventType.Id, contract.EventType.Generation or 1, contract.EventType.Tombstone),
        event_source_id=contract.EventSourceId,
        sequence_number=contract.SequenceNumber,
        occurred=parse_datetime(contract.Occurred.Value),
        event_store=getattr(contract, "EventStore", "") or event_store,
        namespace=getattr(contract, "Namespace", "") or namespace,
        event_source_type=contract.EventSourceType,
        event_stream_type=contract.EventStreamType,
        event_stream_id=contract.EventStreamId,
        correlation_id=correlation_id,
        causation=tuple(
            Causation(
                type=link.Type,
                occurred=parse_datetime(link.Occurred.Value) or datetime.min,
                properties=dict(link.Properties),
            )
            for link in contract.Causation
        ),
        caused_by=identity_from_contract(contract.CausedBy) if contract.HasField("CausedBy") else None,
        tags=tuple(contract.Tags),
        subject=contract.Subject,
        observation_state=EventObservationState(int(contract.ObservationState)),
        named_tags=tuple(NamedTag(tag.Name, tag.Value) for tag in getattr(contract, "NamedTags", ())),
        appended_generation=getattr(contract, "AppendedGeneration", 0) or None,
        event_source=getattr(contract, "EventSource", "") or None,
        rehearsal=getattr(contract, "Rehearsal", "") or None,
        branch=_branch_from_contract(contract),
    )


def _branch_from_contract(contract: Any) -> BranchReference | None:
    # The event sequences service carries the branch as two fields; the observation services as a message.
    if getattr(contract, "BranchName", ""):
        return BranchReference(contract.BranchName, contract.BranchId)
    fields = contract.DESCRIPTOR.fields_by_name
    if "Branch" in fields and contract.HasField("Branch") and contract.Branch.Name:
        return BranchReference(contract.Branch.Name, contract.Branch.Id)
    return None


def _constraint_violations(violations: Iterable[Any]) -> tuple[ConstraintViolation, ...]:
    return tuple(
        ConstraintViolation(
            event_type_id=violation.EventTypeId,
            sequence_number=violation.SequenceNumber,
            constraint_name=violation.ConstraintName,
            message=violation.Message,
            details=dict(violation.Details),
        )
        for violation in violations
    )


def _concurrency_violation(violation: Any) -> ConcurrencyViolation:
    return ConcurrencyViolation(
        event_source_id=violation.EventSourceId,
        expected_sequence_number=violation.ExpectedSequenceNumber,
        actual_sequence_number=violation.ActualSequenceNumber,
    )


def _append_outcome(value: int) -> AppendOutcome:
    try:
        return AppendOutcome(value)
    except ValueError:
        return AppendOutcome.UNKNOWN


def _validate_idempotency_key(key: str) -> None:
    if not key or not key.strip():
        raise ValueError("An idempotency key must not be empty or blank")


def _idempotency_conflicts(conflicts: Iterable[Any]) -> tuple[IdempotencyKeyConflict, ...]:
    return tuple(
        IdempotencyKeyConflict(
            key=conflict.Key,
            existing_sequence_number=conflict.ExistingSequenceNumber,
            stored_event_type_id=conflict.StoredEventTypeId,
            stored_event_type_generation=conflict.StoredEventTypeGeneration,
            requested_generation=conflict.RequestedGeneration,
            reason=(
                IdempotencyConflictReason(conflict.Reason)
                if conflict.Reason in (IdempotencyConflictReason.CONTENT, IdempotencyConflictReason.GENERATION)
                else IdempotencyConflictReason.UNVERIFIABLE
            ),
        )
        for conflict in conflicts
    )


def _append_result(response: Any, *, keyed: bool) -> AppendResult:
    return AppendResult(
        correlation_id=from_bcl_guid(response.CorrelationId),
        sequence_number=response.SequenceNumber,
        constraint_violations=_constraint_violations(response.ConstraintViolations),
        concurrency_violations=(
            (_concurrency_violation(response.ConcurrencyViolation),) if response.HasConcurrencyViolations else ()
        ),
        errors=tuple(response.Errors),
        outcome=_append_outcome(response.Outcome) if keyed else AppendOutcome.COMMITTED,
        idempotency_conflicts=_idempotency_conflicts(response.IdempotencyConflicts) if keyed else (),
    )


def _distinct_concurrency_scopes(scopes: Iterable[ConcurrencyScope]) -> Iterable[ConcurrencyScope]:
    earliest: dict[tuple[bool, str | None, str | None, str | None], ConcurrencyScope] = {}
    for scope in scopes:
        filters = (scope.event_source_id, scope.event_source_type, scope.event_stream_type, scope.event_stream_id)
        previous = earliest.get(filters)
        if previous is None or scope.sequence_number < previous.sequence_number:
            earliest[filters] = scope
    return earliest.values()


def _append_many_result(
    response: Any,
    *,
    outcomes: tuple[AppendOutcome, ...] = (),
    idempotency_conflicts: tuple[IdempotencyKeyConflict, ...] = (),
) -> AppendManyResult:
    return AppendManyResult(
        correlation_id=from_bcl_guid(response.CorrelationId),
        sequence_numbers=tuple(response.SequenceNumbers),
        constraint_violations=_constraint_violations(response.ConstraintViolations),
        concurrency_violations=tuple(_concurrency_violation(v) for v in response.ConcurrencyViolations),
        errors=tuple(response.Errors),
        outcomes=outcomes,
        idempotency_conflicts=idempotency_conflicts,
        schedules=_schedule_results(response),
    )


def _keyed_append_many_result(response: Any) -> AppendManyResult:
    return _append_many_result(
        response,
        outcomes=tuple(_append_outcome(outcome) for outcome in response.Outcomes),
        idempotency_conflicts=_idempotency_conflicts(response.IdempotencyConflicts),
    )


def _record_append_result(
    result: AppendResult | AppendManyResult, observed: _telemetry.Operation, dimensions: _telemetry.Attributes
) -> None:
    if result.constraint_violations:
        _telemetry.instruments.constraint_violations.add(len(result.constraint_violations), dimensions)
    if result.errors:
        _telemetry.instruments.append_errors.add(len(result.errors), dimensions)
    if not result.is_success:
        observed.reject("rejected")
        return
    if committed := _committed_events(result):
        _telemetry.instruments.events_appended.add(committed, dimensions)
    if isinstance(result, AppendResult):
        observed.span.set_attribute(_names.SEQUENCE_NUMBER, result.sequence_number)


def _committed_events(result: AppendResult | AppendManyResult) -> int:
    if isinstance(result, AppendResult):
        return int(result.outcome == AppendOutcome.COMMITTED)
    if result.outcomes:
        return result.outcomes.count(AppendOutcome.COMMITTED)
    return len(result.sequence_numbers)


def _schedule_results(response: Any) -> tuple[ScheduleResult, ...]:
    # Only a plain batch response carries schedules; a keyed batch response is a different message without the field.
    if not isinstance(response, sequences_pb2.AppendManyResponse):
        return ()
    return tuple(schedule_result(schedule) for schedule in response.Schedules)


def _merge_tags(static_tags: Iterable[str], tags: Sequence[str]) -> list[str]:
    static = tuple(static_tags)
    # Keep the original wire representation (including duplicates) when no static tags are present.
    return list(dict.fromkeys((*static, *tags))) if static else list(tags)


def _named_tags_contract(named_tags: Sequence[NamedTag] | None) -> list[sequences_pb2.NamedTag]:
    distinct: dict[tuple[str, str], None] = {}
    for tag in named_tags or ():
        if not isinstance(tag, NamedTag):
            raise ValueError("Named tag collections must contain only NamedTag values")
        distinct[tag.name, tag.value] = None
    return [sequences_pb2.NamedTag(Name=name, Value=value) for name, value in distinct]


def _keyed_batch_tags(
    events: Iterable[object], tags: Sequence[str], *, has_named_tags: bool
) -> tuple[Sequence[str], list[Sequence[str]]]:
    static_by_event = [_tags_of(type(event)) for event in events]
    if not any(static_by_event):
        # The named-tag RPC puts both kinds of tag on each event, even without static tags.
        return ((), [tags] * len(static_by_event)) if has_named_tags else (tags, [()] * len(static_by_event))
    # Like .NET's single-source keyed append, give each event the batch-wide union, with its own tags first.
    batch_tags = _merge_tags((value for static in static_by_event for value in static), tags)
    return (), [_merge_tags(static, batch_tags) for static in static_by_event]


_SingleAppendRequest = (
    sequences_pb2.AppendRequest
    | sequences_pb2.AppendWithNamedTagsRequest
    | sequences_pb2.AppendOnceRequest
    | sequences_pb2.AppendOnceWithNamedTagsRequest
)

# Indexed by whether the append is keyed and whether it has named tags.
_SINGLE_APPEND_CONTRACTS: dict[tuple[bool, bool], tuple[type[_SingleAppendRequest], str]] = {
    (False, False): (sequences_pb2.AppendRequest, "Append"),
    (False, True): (sequences_pb2.AppendWithNamedTagsRequest, "AppendWithNamedTags"),
    (True, False): (sequences_pb2.AppendOnceRequest, "AppendOnce"),
    (True, True): (sequences_pb2.AppendOnceWithNamedTagsRequest, "AppendOnceWithNamedTags"),
}


_AppendResult = TypeVar("_AppendResult", AppendResult, AppendManyResult)


class EventSequence:
    """An event sequence in one event store and namespace. :attr:`EventStore.event_log` is the most used one."""

    def __init__(
        self,
        connection: ChronicleConnection,
        event_types: EventTypes,
        event_store: str,
        namespace: str,
        event_sequence_id: str = EVENT_LOG,
        *,
        event_sources: EventSources | None = None,
    ) -> None:
        self._connection = connection
        self._event_types = event_types
        self._event_sources = event_sources if event_sources is not None else EventSources(connection, event_store)
        self._event_store = event_store
        self._namespace = namespace
        self.id = event_sequence_id

    def __repr__(self) -> str:
        return f"EventSequence(id='{self.id}', event_store='{self._event_store}', namespace='{self._namespace}')"

    @property
    def _stub(self) -> sequences_pb2_grpc.EventSequencesStub:
        return self._connection.stub(sequences_pb2_grpc.EventSequencesStub)

    @staticmethod
    def _definition_scope(route: Route, event_stream_id: str | None) -> ConcurrencyScope | None:
        dimensions = route.dimensions
        if dimensions == ConcurrencyDimensions.NONE:
            return None
        return ConcurrencyScope(
            event_source_id=bool(dimensions & ConcurrencyDimensions.EVENT_SOURCE_ID),
            event_source_type=route.source_type if dimensions & ConcurrencyDimensions.EVENT_SOURCE_TYPE else None,
            event_stream_type=(route.stream_type or _DEFAULT_STREAM_TYPE)
            if dimensions & ConcurrencyDimensions.EVENT_STREAM_TYPE
            else None,
            event_stream_id=(event_stream_id or _DEFAULT_STREAM_ID)
            if dimensions & ConcurrencyDimensions.EVENT_STREAM_ID
            else None,
        )

    async def _scope_at_tail(self, event_source_id: str, scope: ConcurrencyScope) -> ConcurrencyScope:
        tail = await self.get_tail_sequence_number(
            event_source_id=event_source_id if scope.event_source_id else None,
            event_source_type=scope.event_source_type,
            event_stream_type=scope.event_stream_type,
            event_stream_id=scope.event_stream_id,
        )
        return replace(scope, sequence_number=tail)

    async def append(
        self,
        event_source_id: str | uuid.UUID,
        event: object,
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        concurrency_scope: ConcurrencyScope | None = None,
        occurred: datetime | None = None,
        subject: str | None = None,
        named_tags: Sequence[NamedTag] | None = None,
    ) -> AppendResult:
        """Append one event for an event source.

        Returns the :class:`AppendResult`; a refused append is reported in the result, not raised. Call
        :meth:`AppendResult.raise_if_failed` to turn a refusal into an exception.
        """
        return await self._append(
            event_source_id,
            event,
            event_source_type=event_source_type,
            event_stream_type=event_stream_type,
            event_stream_id=event_stream_id,
            tags=tags,
            concurrency_scope=concurrency_scope,
            occurred=occurred,
            subject=subject,
            named_tags=named_tags,
            event_source=event_source,
            event_stream=event_stream,
        )

    async def append_once(
        self,
        event_source_id: str | uuid.UUID,
        event: object,
        idempotency_key: str,
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        concurrency_scope: ConcurrencyScope | None = None,
        occurred: datetime | None = None,
        subject: str | None = None,
        named_tags: Sequence[NamedTag] | None = None,
    ) -> AppendResult:
        """Append one event or return the existing sequence number when the same key already settled it."""
        _validate_idempotency_key(idempotency_key)
        return await self._append(
            event_source_id,
            event,
            event_source_type=event_source_type,
            event_stream_type=event_stream_type,
            event_stream_id=event_stream_id,
            tags=tags,
            concurrency_scope=concurrency_scope,
            occurred=occurred,
            subject=subject,
            named_tags=named_tags,
            idempotency_key=idempotency_key,
            event_source=event_source,
            event_stream=event_stream,
        )

    async def _append(
        self,
        event_source_id: str | uuid.UUID,
        event: object,
        *,
        event_source_type: str | None,
        event_stream_type: str | None,
        event_stream_id: str | None,
        tags: Sequence[str],
        concurrency_scope: ConcurrencyScope | None,
        occurred: datetime | None,
        subject: str | None,
        named_tags: Sequence[NamedTag] | None,
        idempotency_key: str | None = None,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
    ) -> AppendResult:
        contract_tags = _named_tags_contract(named_tags)
        source_id = str(event_source_id)
        route = resolve_append_route(
            self._event_sources, event_source, event_stream, event_source_type, event_stream_type
        )
        if route is not None:
            event_source_type = route.source_type
            event_stream_type = route.stream_type or event_stream_type
            if concurrency_scope is None and (scope := self._definition_scope(route, event_stream_id)) is not None:
                concurrency_scope = await self._scope_at_tail(source_id, scope)
        request_type, rpc_name = _SINGLE_APPEND_CONTRACTS[idempotency_key is not None, bool(contract_tags)]
        extra_fields: dict[str, Any] = {"NamedTags": contract_tags} if contract_tags else {}
        if idempotency_key is not None:
            extra_fields["IdempotencyKey"] = idempotency_key
        request = request_type(
            EventStore=self._event_store,
            Namespace=self._namespace,
            EventSequenceId=self.id,
            EventSourceId=source_id,
            EventSourceType=event_source_type,
            EventStreamType=event_stream_type,
            EventStreamId=event_stream_id,
            EventType=_event_type_contract(event_type_of(event)),
            Content=to_json(event),
            CorrelationId=to_bcl_guid(current_correlation_id()),
            Tags=_merge_tags(_tags_of(type(event)), tags),
            Subject=subject or source_id,
            Causation=[_causation_contract(link) for link in current_causation()],
            CausedBy=_identity_contract(current_identity()),
            ConcurrencyScope=concurrency_scope._to_contract() if concurrency_scope else _NO_CONCURRENCY,
            **extra_fields,
        )
        if route is not None:
            request.EventSource = route.definition.name
        if occurred is not None:
            request.Occurred.Value = format_datetime(occurred)
        return await self._send_append(
            getattr(self._stub, rpc_name), request, partial(_append_result, keyed=idempotency_key is not None), count=1
        )

    async def schedule_append(
        self,
        key: str,
        due: datetime,
        event_source_id: str | uuid.UUID,
        event: object,
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        occurred: datetime | None = None,
        subject: str | None = None,
        named_tags: Sequence[NamedTag] | None = None,
    ) -> ScheduleResult:
        """Schedule an event to be appended when it is due.

        Chronicle stores the intent durably and appends the event itself, so no timer, poller or cron job is needed
        and nothing is lost when the application restarts.

        ``key`` names the intent and is unique in the event sequence; choose it from the business meaning, such as
        ``"trial:vessel-1"``. Scheduling a key that is pending replaces it, scheduling the same content again changes
        nothing, and scheduling a key whose earlier schedule ended starts a new revision.

        A schedule is stored intent, not a future event: nothing takes a sequence number or reaches an observer until
        the event is due. The event is then appended once, as the identity that scheduled it, however delivery repeats.
        It is held until it is due, so an event type with personal or protected data is rejected.

        A rejected event is reported in the result (``status`` :attr:`ScheduleStatus.REJECTED` and its ``errors``), not
        raised. Without ``occurred`` the event occurred when it was due.

        Raises :class:`ScheduledAppendsNotSupportedError`, before anything is sent, when the kernel does not
        advertise the ``scheduled-appends`` capability.
        """
        require_scheduled_appends(self._connection.capabilities)
        if not key or not key.strip():
            raise ValueError("A schedule key must not be empty or blank")
        contract_tags = _named_tags_contract(named_tags)
        source_id = str(event_source_id)
        route = resolve_append_route(
            self._event_sources, event_source, event_stream, event_source_type, event_stream_type
        )
        if route is not None:
            event_source_type = route.source_type
            event_stream_type = route.stream_type or event_stream_type
        request = sequences_pb2.ScheduleAppendRequest(
            EventStore=self._event_store,
            Namespace=self._namespace,
            EventSequenceId=self.id,
            Key=key,
            EventSourceId=source_id,
            EventSourceType=event_source_type,
            EventStreamType=event_stream_type,
            EventStreamId=event_stream_id,
            EventType=_event_type_contract(event_type_of(event)),
            Content=to_json(event),
            NamedTags=contract_tags,
            CorrelationId=to_bcl_guid(current_correlation_id()),
            Tags=_merge_tags(_tags_of(type(event)), tags),
            Subject=subject or source_id,
            Causation=[_causation_contract(link) for link in current_causation()],
            CausedBy=_identity_contract(current_identity()),
        )
        request.Due.Value = format_datetime(due)
        if route is not None:
            request.EventSource = route.definition.name
        if occurred is not None:
            request.Occurred.Value = format_datetime(occurred)
        result = await self._stub.ScheduleAppend(request)
        ensure_command_succeeded(result, "schedule an append")
        return schedule_result(result.Response)

    async def cancel_scheduled_append(self, key: str) -> CancelResult:
        """Cancel a scheduled append that is still pending, so its event is never appended.

        A cancel and the delivery cannot both win: whichever Chronicle commits first decides. A schedule that is
        already being delivered, or was delivered, is not cancelled, and the result says which.
        """
        require_scheduled_appends(self._connection.capabilities)
        result = await self._stub.CancelScheduledAppend(
            sequences_pb2.CancelScheduledAppendRequest(
                EventStore=self._event_store, Namespace=self._namespace, EventSequenceId=self.id, Key=key
            )
        )
        ensure_command_succeeded(result, "cancel a scheduled append")
        return cancel_result(result.Response)

    async def get_scheduled_append(self, key: str) -> ScheduledAppend | None:
        """Get a scheduled append, or ``None`` when the key has none."""
        require_scheduled_appends(self._connection.capabilities)
        result = await self._stub.GetScheduledAppend(
            sequences_pb2.GetScheduledAppendRequest(
                EventStore=self._event_store, Namespace=self._namespace, EventSequenceId=self.id, Key=key
            )
        )
        ensure_query_succeeded(result, "get a scheduled append")
        return scheduled_append(result.Data) if result.HasField("Data") else None

    async def get_scheduled_appends(
        self,
        *,
        event_source_id: str | uuid.UUID | None = None,
        state: ScheduledAppendState | None = None,
        limit: int | None = None,
    ) -> list[ScheduledAppend]:
        """Get the scheduled appends of the event sequence, earliest due first.

        ``limit`` defaults to 100 and is at most 1000.
        """
        require_scheduled_appends(self._connection.capabilities)
        result = await self._stub.GetScheduledAppends(
            sequences_pb2.GetScheduledAppendsRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                EventSequenceId=self.id,
                EventSourceId=str(event_source_id) if event_source_id is not None else "",
                State=state_filter(state),
                Limit=limit or 0,
            )
        )
        ensure_query_succeeded(result, "get scheduled appends")
        return [scheduled_append(item) for item in result.Data]

    async def _batch_concurrency_scopes(
        self,
        source_id: str,
        events: Sequence[tuple[object, Route | None, str | None]],
        explicit_scope: ConcurrencyScope | None,
        *,
        keyed: bool = False,
    ) -> list[sequences_pb2.EventSourceConcurrencyScope]:
        if explicit_scope is not None:
            return [
                sequences_pb2.EventSourceConcurrencyScope(EventSourceId=source_id, Scope=explicit_scope._to_contract())
            ]

        scopes = [
            scope
            for _, route, stream_id in events
            if route is not None and (scope := self._definition_scope(route, stream_id)) is not None
        ]
        if keyed and len(set(scopes)) > 1:
            raise ValueError(
                "append_many_once cannot use multiple concurrency scopes for one event source id; "
                "pass a single explicit concurrency_scope"
            )
        scopes_at_tail = [await self._scope_at_tail(source_id, scope) for scope in scopes]
        return [
            sequences_pb2.EventSourceConcurrencyScope(EventSourceId=source_id, Scope=scope._to_contract())
            for scope in _distinct_concurrency_scopes(scopes_at_tail)
        ]

    def _resolve_batch(
        self,
        events: Sequence[object],
        event_source: EventSourceReference | None,
        event_stream: str | None,
        event_stream_id: str | None,
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
    ) -> list[tuple[object, Route | None, str | None]]:
        if not events:
            resolve_append_route(self._event_sources, event_source, event_stream, event_source_type, event_stream_type)
        return [
            resolve_routed_event(
                self._event_sources,
                event,
                event_source,
                event_stream,
                event_stream_id,
                event_source_type,
                event_stream_type,
            )
            for event in events
        ]

    async def append_many(
        self,
        event_source_id: str | uuid.UUID,
        events: Sequence[object],
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        concurrency_scope: ConcurrencyScope | None = None,
        occurred: datetime | None = None,
        named_tags: Sequence[NamedTag] | None = None,
    ) -> AppendManyResult:
        """Append several events for one event source in a single transaction: all of them are appended, or none."""
        contract_tags = _named_tags_contract(named_tags)
        source_id = str(event_source_id)
        if (
            event_source is not None
            or event_stream is not None
            or event_stream_id not in (None, "", _DEFAULT_STREAM_ID)
            or any(isinstance(event, Routed) for event in events)
        ):
            resolved = self._resolve_batch(events, event_source, event_stream, event_stream_id)
            return await self._append_many_for_event_sources(
                source_id, resolved, tags, concurrency_scope, occurred, named_tags=contract_tags
            )
        events_to_append: list[dict[str, Any]] = []
        static_tags: list[str] = []
        for event in events:
            entry = dict(
                EventType=_event_type_contract(event_type_of(event)), Content=to_json(event), Subject=source_id
            )
            if contract_tags:
                entry["NamedTags"] = contract_tags
            events_to_append.append(entry)
            static_tags.extend(_tags_of(type(event)))
        request_type = (
            sequences_pb2.AppendManyWithNamedTagsRequest if contract_tags else sequences_pb2.AppendManyRequest
        )
        request = request_type(
            EventStore=self._event_store,
            Namespace=self._namespace,
            EventSequenceId=self.id,
            EventSourceId=source_id,
            Events=events_to_append,
            CorrelationId=to_bcl_guid(current_correlation_id()),
            Tags=_merge_tags(static_tags, tags),
            Causation=[_causation_contract(link) for link in current_causation()],
            CausedBy=_identity_contract(current_identity()),
            ConcurrencyScope=concurrency_scope._to_contract() if concurrency_scope else _NO_CONCURRENCY,
        )
        if occurred is not None:
            request.Occurred.Value = format_datetime(occurred)
        append = self._stub.AppendManyWithNamedTags if contract_tags else self._stub.AppendMany
        return await self._send_append(append, request, _append_many_result, count=len(request.Events), batch=True)

    async def _append_many_for_event_sources(
        self,
        source_id: str,
        resolved: Sequence[tuple[object, Route | None, str | None]],
        tags: Sequence[str],
        concurrency_scope: ConcurrencyScope | None,
        occurred: datetime | None,
        *,
        named_tags: Sequence[sequences_pb2.NamedTag],
        schedules: Sequence[sequences_pb2.ScheduledEvent] = (),
    ) -> AppendManyResult:
        occurred_contract = (
            sequences_pb2.SerializableDateTimeOffset(Value=format_datetime(occurred)) if occurred is not None else None
        )
        entries = [
            _event_for_source(source_id, event, route, stream_id, occurred_contract, named_tags=named_tags)
            for event, route, stream_id in resolved
        ]
        request_type = (
            sequences_pb2.AppendManyForEventSourcesWithNamedTagsRequest
            if named_tags
            else sequences_pb2.AppendManyForEventSourcesRequest
        )
        request = request_type(
            EventStore=self._event_store,
            Namespace=self._namespace,
            EventSequenceId=self.id,
            Events=entries,
            CorrelationId=to_bcl_guid(current_correlation_id()),
            Tags=_merge_tags((tag for event, _, _ in resolved for tag in _tags_of(type(event))), tags),
            Causation=[_causation_contract(link) for link in current_causation()],
            CausedBy=_identity_contract(current_identity()),
            ConcurrencyScopes=await self._batch_concurrency_scopes(source_id, resolved, concurrency_scope),
        )
        if schedules:
            request.Schedules.extend(schedules)
        append = (
            self._stub.AppendManyForEventSourcesWithNamedTags if named_tags else self._stub.AppendManyForEventSources
        )
        return await self._send_append(append, request, _append_many_result, count=len(request.Events), batch=True)

    async def append_many_with_schedules(
        self,
        event_source_id: str | uuid.UUID,
        events: Sequence[object],
        schedules: Sequence[ScheduledEvent],
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        concurrency_scope: ConcurrencyScope | None = None,
        occurred: datetime | None = None,
    ) -> AppendManyResult:
        """Append events and schedule appends in one commit: they exist together or not at all.

        Use it where a command records a fact and the moment it ends, such as ``TrialGranted`` with a scheduled
        ``TrialExpired``. Two calls fail apart: schedule first and a refused append leaves a schedule for a trial that
        never started; append first and a crash leaves a trial that never ends.

        Everything the append refuses (a constraint, a concurrency check) refuses the schedules too, and everything a
        schedule refuses (an invalid key, an unregistered event type, personal or protected data) refuses the append:
        the result is not a success, its ``errors`` start with ``"SchedulesRefused"`` or ``"SchedulesDelivering"``
        (a key is being delivered right now: retry), and nothing was appended or scheduled. ``schedules`` of a
        successful result has one :class:`ScheduleResult` per schedule, in order.

        ``events`` must not be empty, and a key can appear once in an append. Raises
        :class:`ScheduledAppendsNotSupportedError`, before anything is sent, when the kernel does not advertise the
        ``append-with-schedules`` capability; there is no fallback to two calls.
        """
        require_append_with_schedules(self._connection.capabilities)
        if not events:
            raise ValueError("An append that carries scheduled appends needs at least one event")
        scheduled = list(schedules)
        if any(not schedule.key or not schedule.key.strip() for schedule in scheduled):
            raise ValueError("A schedule key must not be empty or blank")
        if len({schedule.key for schedule in scheduled}) != len(scheduled):
            raise ValueError("A key can be scheduled only once in an append")
        source_id = str(event_source_id)
        resolved = self._resolve_batch(events, event_source, event_stream, event_stream_id)
        entries = [self._scheduled_event_contract(schedule) for schedule in scheduled]
        return await self._append_many_for_event_sources(
            source_id, resolved, tags, concurrency_scope, occurred, named_tags=(), schedules=entries
        )

    def _scheduled_event_contract(self, schedule: ScheduledEvent) -> sequences_pb2.ScheduledEvent:
        source_id = str(schedule.event_source_id)
        route = resolve_append_route(
            self._event_sources,
            schedule.event_source,
            schedule.event_stream,
            schedule.event_source_type,
            schedule.event_stream_type,
        )
        occurred = (
            sequences_pb2.SerializableDateTimeOffset(Value=format_datetime(schedule.occurred))
            if schedule.occurred is not None
            else None
        )
        entry = _event_for_source(
            source_id,
            schedule.event,
            route,
            schedule.event_stream_id,
            occurred,
            event_source_type=schedule.event_source_type,
            event_stream_type=schedule.event_stream_type,
            subject=schedule.subject,
            tags=_merge_tags(_tags_of(type(schedule.event)), schedule.tags),
        )
        entry["Causation"] = [_causation_contract(link) for link in current_causation()]
        contract = sequences_pb2.ScheduledEvent(Key=schedule.key, Event=entry)
        contract.Due.Value = format_datetime(schedule.due)
        return contract

    async def append_many_once(
        self,
        event_source_id: str | uuid.UUID,
        events: Sequence[tuple[object, str]],
        *,
        event_source: EventSourceReference | None = None,
        event_stream: str | None = None,
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
        tags: Sequence[str] = (),
        concurrency_scope: ConcurrencyScope | None = None,
        occurred: datetime | None = None,
        subject: str | None = None,
        named_tags: Sequence[NamedTag] | None = None,
    ) -> AppendManyResult:
        """Append ``(event, idempotency_key)`` pairs for one source, committing any new events as one batch.

        Pass an explicit scope if the event routes resolve to more than one definition scope.
        """
        # Snapshot the pairs first, so serializing an event cannot change a key after it was validated.
        pairs = [(event, key) for event, key in events]
        for _, key in pairs:
            _validate_idempotency_key(key)
        source_id = str(event_source_id)
        occurred_contract = (
            sequences_pb2.SerializableDateTimeOffset(Value=format_datetime(occurred)) if occurred is not None else None
        )
        resolved = self._resolve_batch(
            [event for event, _ in pairs],
            event_source,
            event_stream,
            event_stream_id,
            event_source_type,
            event_stream_type,
        )
        contract_tags = _named_tags_contract(named_tags)
        request_tags, tags_by_event = _keyed_batch_tags(
            (event for event, _, _ in resolved), tags, has_named_tags=bool(contract_tags)
        )
        request_type = (
            sequences_pb2.AppendManyOnceWithNamedTagsRequest if contract_tags else sequences_pb2.AppendManyOnceRequest
        )
        request = request_type(
            EventStore=self._event_store,
            Namespace=self._namespace,
            EventSequenceId=self.id,
            Events=[
                dict(
                    Event=_event_for_source(
                        source_id,
                        event,
                        route,
                        stream_id,
                        occurred_contract,
                        event_source_type=event_source_type,
                        event_stream_type=event_stream_type,
                        subject=subject,
                        tags=event_tags,
                        named_tags=contract_tags,
                    ),
                    IdempotencyKey=key,
                )
                for (_, key), (event, route, stream_id), event_tags in zip(pairs, resolved, tags_by_event, strict=True)
            ],
            CorrelationId=to_bcl_guid(current_correlation_id()),
            Tags=list(request_tags),
            Causation=[_causation_contract(link) for link in current_causation()],
            CausedBy=_identity_contract(current_identity()),
            ConcurrencyScopes=await self._batch_concurrency_scopes(source_id, resolved, concurrency_scope, keyed=True),
        )
        append = self._stub.AppendManyOnceWithNamedTags if contract_tags else self._stub.AppendManyOnce
        return await self._send_append(
            append, request, _keyed_append_many_result, count=len(request.Events), batch=True
        )

    async def _send_append(
        self,
        rpc: Callable[[Any], Awaitable[Any]],
        request: Any,
        parse: Callable[[Any], _AppendResult],
        *,
        count: int,
        batch: bool = False,
    ) -> _AppendResult:
        dimensions = _telemetry.routing_attributes(self._event_store, self._namespace, self.id)
        attributes: _telemetry.Attributes = {**dimensions, _names.EVENT_COUNT: count}
        if not batch:
            dimensions[_names.EVENT_TYPE_ID] = request.EventType.Id
            attributes[_names.EVENT_TYPE_ID] = request.EventType.Id
            attributes[_names.EVENT_TYPE_GENERATION] = request.EventType.Generation
            if request.EventSourceType:
                attributes[_names.EVENT_SOURCE_TYPE] = request.EventSourceType
        dimensions = _telemetry.instruments.metric_dimensions(dimensions)
        with _telemetry.operation(
            _telemetry.instruments.append_many if batch else _telemetry.instruments.append,
            attributes,
            dimensions,
            correlation_id=str(from_bcl_guid(request.CorrelationId)),
        ) as observed:
            if batch:
                _telemetry.instruments.batch_appends.add(1, dimensions)
            try:
                command = await rpc(request)
                ensure_command_succeeded(command, "append events" if batch else "append an event")
                result = parse(command.Response)
            except Exception:
                _telemetry.instruments.append_errors.add(1, dimensions)
                raise
            _record_append_result(result, observed, dimensions)
            return result

    async def get_for_event_source_id(
        self,
        event_source_id: str | uuid.UUID,
        *,
        event_types: Iterable[type] = (),
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
    ) -> list[AppendedEvent]:
        """All events for an event source, optionally only of the given event types, in sequence order."""
        result = await self._stub.ForEventSourceIdAndEventTypes(
            sequences_pb2.ForEventSourceIdAndEventTypesRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                EventSequenceId=self.id,
                EventSourceId=str(event_source_id),
                EventTypeIds=_join_event_type_ids(event_types),
                EventSourceType=event_source_type or "",
                EventStreamType=event_stream_type or "",
                EventStreamId=event_stream_id or "",
            )
        )
        ensure_query_succeeded(result, "get events for an event source")
        return [self._appended_event(event) for event in result.Data]

    async def get_from(
        self,
        sequence_number: int = EventSequenceNumber.FIRST,
        *,
        event_source_id: str | uuid.UUID | None = None,
        event_types: Iterable[type] = (),
    ) -> list[AppendedEvent]:
        """Events from a sequence number on, optionally for one event source and only of the given event types."""
        result = await self._stub.FromSequenceNumber(
            sequences_pb2.FromSequenceNumberRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                EventSequenceId=self.id,
                FromEventSequenceNumber=sequence_number,
                EventSourceId=str(event_source_id) if event_source_id is not None else "",
                EventTypeIds=_join_event_type_ids(event_types),
            )
        )
        ensure_query_succeeded(result, "get events")
        return [self._appended_event(event) for event in result.Data]

    async def has_events_for(self, event_source_id: str | uuid.UUID) -> bool:
        """Whether any event was appended for an event source."""
        result = await self._stub.HasEventsForEventSourceId(
            sequences_pb2.HasEventsForEventSourceIdRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                EventSequenceId=self.id,
                EventSourceId=str(event_source_id),
            )
        )
        ensure_query_succeeded(result, "check for events")
        return bool(result.Data.HasEvents)

    async def get_tail_sequence_number(
        self,
        *,
        event_source_id: str | uuid.UUID | None = None,
        event_types: Iterable[type] = (),
        event_source_type: str | None = None,
        event_stream_type: str | None = None,
        event_stream_id: str | None = None,
    ) -> int:
        """The sequence number of the last matching event, or :attr:`EventSequenceNumber.UNAVAILABLE` when none."""
        result = await self._stub.TailSequenceNumber(
            sequences_pb2.TailSequenceNumberRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                EventSequenceId=self.id,
                EventSourceId=str(event_source_id) if event_source_id is not None else "",
                EventTypeIds=_join_event_type_ids(event_types),
                EventSourceType=event_source_type or "",
                EventStreamType=event_stream_type or "",
                EventStreamId=event_stream_id or "",
            )
        )
        ensure_query_succeeded(result, "get the tail sequence number")
        return int(result.Data.SequenceNumber)

    def _appended_event(self, contract: Any) -> AppendedEvent:
        context = event_context_from_contract(contract.Context, self._event_store, self._namespace)
        return AppendedEvent(context, deserialize_event(self._event_types, context.event_type.id, contract.Content))


def _event_for_source(
    source_id: str,
    event: object,
    route: Route | None,
    stream_id: str | None,
    occurred: sequences_pb2.SerializableDateTimeOffset | None,
    *,
    event_source_type: str | None = None,
    event_stream_type: str | None = None,
    subject: str | None = None,
    tags: Sequence[str] = (),
    named_tags: Sequence[sequences_pb2.NamedTag] = (),
) -> dict[str, Any]:
    entry = dict(
        EventSourceId=source_id,
        EventSourceType=route.source_type if route else event_source_type,
        EventStreamType=(route.stream_type if route else None) or event_stream_type,
        EventStreamId=stream_id,
        EventType=_event_type_contract(event_type_of(event)),
        Content=to_json(event),
        Occurred=occurred,
        Subject=subject or source_id,
        Tags=tags,
    )
    if route is not None:
        entry["EventSource"] = route.definition.name
    if named_tags:
        entry["NamedTags"] = named_tags
    return entry


def deserialize_event(
    event_types: EventTypes, event_type_id: str, content: str, *, event_class: type | None = None
) -> Any:
    """Deserialize event content into its class, or into plain JSON values when the type is unknown.

    ``event_class`` decodes into that class instead of the one known for ``event_type_id``. Pinned observers pass their
    handler's class, because the kernel delivers content in the generation that class declares.
    """
    data = load_json(content) if content else {}
    cls = event_class if event_class is not None else event_types.type_for(event_type_id)
    return from_wire(cls if cls is not None else Any, data)


def _join_event_type_ids(event_types: Iterable[type]) -> str:
    # The kernel takes filter event types as one comma-joined string, not a repeated field.
    return ",".join(event_type_of(cls).id for cls in event_types)


class EventLog(EventSequence):
    """The event log: the default event sequence of an event store, and the one branches are started from."""

    def __init__(
        self,
        connection: ChronicleConnection,
        event_types: EventTypes,
        event_store: str,
        namespace: str,
        *,
        event_sources: EventSources | None = None,
        branches: Branches | None = None,
    ) -> None:
        super().__init__(connection, event_types, event_store, namespace, EVENT_LOG, event_sources=event_sources)
        self._branches = branches

    async def branch(self, name: str, branch_id: str, lease: BranchLease, *, tags: Iterable[str] = ()) -> Branch:
        """Start a branch of the event log, held by ``lease``. The same as :meth:`Branches.start` from main."""
        if self._branches is None:
            raise BranchesNotSupportedError()
        return await self._branches.start(name, branch_id, lease, tags=tags)
