# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Scheduled appends: events Chronicle appends when they are due. See :meth:`EventSequence.schedule_append`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Final

from cratis_chronicle_contracts import sequences_pb2

from ._wire import parse_datetime
from .errors import ChronicleError

#: The capability the kernel advertises from ``CheckCompatibility`` when it can store and deliver scheduled appends.
SCHEDULED_APPENDS_CAPABILITY: Final = "scheduled-appends"

#: The capability the kernel advertises when it commits scheduled appends together with the events of an append.
APPEND_WITH_SCHEDULES_CAPABILITY: Final = "append-with-schedules"


class ScheduledAppendsNotSupportedError(ChronicleError):
    """The connected kernel does not support scheduled appends. Nothing was scheduled."""

    def __init__(self) -> None:
        super().__init__("The Chronicle kernel does not support scheduled appends (it needs 19.244.0 or later).")


@dataclass(frozen=True, slots=True)
class ScheduledEvent:
    """An event to append when it is due, committed with the events of :meth:`EventSequence.append_many_with_schedules`.

    ``key`` names the schedule and is unique in the event sequence: a pending schedule of the same key is replaced,
    and the same content again changes nothing. ``due`` is when the event is appended; a time in the past is appended
    as soon as the kernel delivers it. ``event_source_id`` is the event source the event is appended to.
    """

    key: str
    due: datetime
    event_source_id: str
    event: object
    event_source: Any = None
    event_stream: str | None = None
    event_source_type: str | None = None
    event_stream_type: str | None = None
    event_stream_id: str | None = None
    tags: tuple[str, ...] = ()
    occurred: datetime | None = None
    subject: str | None = None


class ScheduleStatus(Enum):
    """The outcome of scheduling an append."""

    SCHEDULED = "scheduled"
    """A new schedule, or a new revision that replaced a pending one."""

    ALREADY_SCHEDULED = "already_scheduled"
    """The same content is already pending for the key; nothing changed."""

    DELIVERING = "delivering"
    """The key is being delivered right now and cannot be replaced; try again afterwards."""

    REJECTED = "rejected"
    """The event cannot be scheduled. See :attr:`ScheduleResult.errors`."""


class CancelStatus(Enum):
    """The outcome of cancelling a scheduled append."""

    CANCELLED = "cancelled"
    NOT_FOUND = "not_found"
    DELIVERED = "delivered"
    """The event is already in the event sequence, so it cannot be cancelled."""

    DELIVERING = "delivering"
    """It is being delivered right now; it is too late to cancel."""

    FAILED = "failed"
    ALREADY_CANCELLED = "already_cancelled"


class ScheduledAppendState(Enum):
    """The state of a scheduled append."""

    PENDING = "pending"
    DELIVERING = "delivering"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ScheduleResult:
    """The result of scheduling an append.

    ``revision`` is the revision now stored for the key, and ``0`` when the append was rejected.
    """

    status: ScheduleStatus
    revision: int
    errors: tuple[str, ...] = ()

    @property
    def is_scheduled(self) -> bool:
        """Whether the event will be appended when it is due: scheduled now, or already."""
        return self.status in (ScheduleStatus.SCHEDULED, ScheduleStatus.ALREADY_SCHEDULED)


@dataclass(frozen=True, slots=True)
class CancelResult:
    """The result of cancelling a scheduled append."""

    status: CancelStatus

    @property
    def is_cancelled(self) -> bool:
        """Whether the schedule is guaranteed never to append its event: cancelled now or earlier."""
        return self.status in (CancelStatus.CANCELLED, CancelStatus.ALREADY_CANCELLED)


@dataclass(frozen=True, slots=True)
class ScheduledAppend:
    """The state of a scheduled append."""

    key: str
    revision: int
    event_source_id: str
    event_type: str
    due: datetime | None
    state: ScheduledAppendState
    scheduled_at: datetime | None
    attempts: int
    next_attempt: datetime | None
    ended_at: datetime | None
    sequence_number: int | None
    """The sequence number the event got, once delivered."""

    last_error: str | None


_SCHEDULE_STATUS: Final = {
    sequences_pb2.ScheduleAppendStatus.Scheduled: ScheduleStatus.SCHEDULED,
    sequences_pb2.ScheduleAppendStatus.AlreadyScheduled: ScheduleStatus.ALREADY_SCHEDULED,
    sequences_pb2.ScheduleAppendStatus.SCHEDULE_APPEND_STATUS_Delivering: ScheduleStatus.DELIVERING,
    sequences_pb2.ScheduleAppendStatus.Rejected: ScheduleStatus.REJECTED,
}

_CANCEL_STATUS: Final = {
    sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Cancelled: CancelStatus.CANCELLED,
    sequences_pb2.CancelScheduledAppendStatus.NotFound: CancelStatus.NOT_FOUND,
    sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Delivered: CancelStatus.DELIVERED,
    sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Delivering: CancelStatus.DELIVERING,
    sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Failed: CancelStatus.FAILED,
    sequences_pb2.CancelScheduledAppendStatus.AlreadyCancelled: CancelStatus.ALREADY_CANCELLED,
}

_STATE: Final = {
    sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Pending: ScheduledAppendState.PENDING,
    sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Delivering: ScheduledAppendState.DELIVERING,
    sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Delivered: ScheduledAppendState.DELIVERED,
    sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Cancelled: ScheduledAppendState.CANCELLED,
    sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Failed: ScheduledAppendState.FAILED,
}

_STATE_FILTER: Final[dict[ScheduledAppendState | None, sequences_pb2.ScheduledAppendStateFilter]] = {
    None: sequences_pb2.ScheduledAppendStateFilter.Any,
    ScheduledAppendState.PENDING: sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Pending,
    ScheduledAppendState.DELIVERING: sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Delivering,
    ScheduledAppendState.DELIVERED: sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Delivered,
    ScheduledAppendState.CANCELLED: sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Cancelled,
    ScheduledAppendState.FAILED: sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Failed,
}


def require_append_with_schedules(capabilities: object) -> None:
    """Raise :class:`ScheduledAppendsNotSupportedError` unless the kernel commits schedules with an append.

    There is no fallback to two calls: they would not be atomic.
    """
    if capabilities is None or APPEND_WITH_SCHEDULES_CAPABILITY not in capabilities:  # type: ignore[operator]
        raise ScheduledAppendsNotSupportedError


def require_scheduled_appends(capabilities: object) -> None:
    """Raise :class:`ScheduledAppendsNotSupportedError` unless the kernel advertised the capability."""
    if capabilities is None or SCHEDULED_APPENDS_CAPABILITY not in capabilities:  # type: ignore[operator]
        raise ScheduledAppendsNotSupportedError


def state_filter(state: ScheduledAppendState | None) -> sequences_pb2.ScheduledAppendStateFilter:
    """The wire filter for a state, or for any state when ``None``."""
    return _STATE_FILTER[state]


def schedule_result(response: Any) -> ScheduleResult:
    """Convert the response to scheduling an append."""
    return ScheduleResult(_SCHEDULE_STATUS[response.Status], int(response.Revision), tuple(response.Errors))


def cancel_result(response: Any) -> CancelResult:
    """Convert the response to cancelling a scheduled append."""
    return CancelResult(_CANCEL_STATUS[response.Status])


def scheduled_append(response: Any) -> ScheduledAppend:
    """Convert a scheduled append snapshot."""
    state = _STATE[response.State]
    return ScheduledAppend(
        key=response.Key,
        revision=int(response.Revision),
        event_source_id=response.EventSourceId,
        event_type=response.EventType,
        due=parse_datetime(response.Due.Value),
        state=state,
        scheduled_at=parse_datetime(response.ScheduledAt.Value),
        attempts=int(response.Attempts),
        next_attempt=parse_datetime(response.NextAttempt.Value),
        ended_at=parse_datetime(response.EndedAt.Value),
        # The wire carries an absent sequence number as zero; only a delivered schedule has one.
        sequence_number=int(response.SequenceNumber) if state is ScheduledAppendState.DELIVERED else None,
        last_error=response.LastError or None,
    )
