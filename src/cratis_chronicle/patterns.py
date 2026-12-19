# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Query the behavior patterns Chronicle mined for an event store and namespace."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType

from cratis_chronicle_contracts import patterns_pb2 as contracts
from cratis_chronicle_contracts import patterns_pb2_grpc

from ._wire import ensure_query_succeeded, parse_datetime
from .connection import ChronicleConnection

__all__ = ["BehaviorPattern", "FacetName", "FacetSet", "Patterns", "TimeBucket", "to_time_bucket"]

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class FacetName(str, Enum):
    """Well-known facet names as they appear in Chronicle pattern queries."""

    UNSPECIFIED = ""
    COMMAND_TYPE = "CommandType"
    INITIATOR_TYPE = "InitiatorType"
    INITIATOR_ID = "InitiatorId"
    ON_BEHALF_OF = "OnBehalfOf"
    CAUSED_BY_COMMAND = "CausedByCommand"
    CORRELATION_ROOT_ID = "CorrelationRootId"
    AGGREGATE_TYPE = "AggregateType"
    YEAR = "Year"
    MONTH = "Month"
    DAY = "Day"
    TIME_BUCKET = "TimeBucket"


@dataclass(frozen=True, slots=True, init=False, eq=False)
class FacetSet(Mapping[str, str]):
    """An immutable set of named string values describing a situation."""

    _facets: Mapping[str, str]

    def __init__(self, facets: Mapping[str, str] | None = None) -> None:
        object.__setattr__(self, "_facets", MappingProxyType(dict(facets or ())))

    def __getitem__(self, name: str) -> str:
        return self._facets[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self._facets)

    def __len__(self) -> int:
        return len(self._facets)

    def with_(self, name: str, value: str) -> FacetSet:
        """Return a new set with the named facet added or replaced."""
        return FacetSet({**self._facets, name: value})


class TimeBucket(str, Enum):
    """The parts of the day Chronicle uses when mining behavior patterns."""

    EARLY_MORNING = "EarlyMorning"
    MORNING = "Morning"
    MIDDAY = "Midday"
    AFTERNOON = "Afternoon"
    EVENING = "Evening"
    NIGHT = "Night"


def to_time_bucket(moment: datetime) -> TimeBucket:
    """Bucket the hour in the moment's own offset, treating a naive datetime as UTC."""
    hour = moment.hour
    if 5 <= hour < 8:
        return TimeBucket.EARLY_MORNING
    if 8 <= hour < 11:
        return TimeBucket.MORNING
    if 11 <= hour < 14:
        return TimeBucket.MIDDAY
    if 14 <= hour < 17:
        return TimeBucket.AFTERNOON
    if 17 <= hour < 22:
        return TimeBucket.EVENING
    return TimeBucket.NIGHT


@dataclass(frozen=True, slots=True)
class BehaviorPattern:
    """A recurring combination of facets Chronicle established for a scope."""

    grouping_key: str
    facets: FacetSet
    occurrences: int
    confidence: float
    support: float
    weight: float
    first_seen: datetime | None
    last_seen: datetime | None

    @property
    def specificity(self) -> int:
        """The number of facets the pattern constrains."""
        return len(self.facets)


class Patterns:
    """Behavior pattern queries for the enclosing event store and namespace."""

    def __init__(self, connection: ChronicleConnection, event_store: str, namespace: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace

    @property
    def _stub(self) -> patterns_pb2_grpc.PatternsStub:
        return self._connection.stub(patterns_pb2_grpc.PatternsStub)

    async def get_patterns(self, scope: str, facets: FacetSet) -> list[BehaviorPattern]:
        """Match patterns describing the supplied facets, most specific and confident first.

        Unlike :meth:`patterns_at`, this matches only patterns whose facets are all supplied, including the command
        type if the pattern names one. An empty list means no established patterns matched above the server threshold.
        """
        result = await self._stub.MatchingPatterns(
            contracts.MatchingPatternsRequest(
                EventStore=self._event_store, Namespace=self._namespace, GroupingKey=scope, Context=dict(facets)
            )
        )
        return _read_patterns(result, "get matching patterns")

    async def patterns_at(
        self, scope: str, moment: datetime | None = None, also_constraining: FacetSet | None = None
    ) -> list[BehaviorPattern]:
        """Discover usual actions at a moment, most likely first, without needing to supply a command type.

        Unlike :meth:`get_patterns`, this asks which actions usually occur in the supplied context. The moment
        defaults to now in the application's local timezone. An explicit moment keeps its own offset (naive means
        UTC), and its day and time bucket replace any values for those facets in ``also_constraining``.
        """
        at = moment if moment is not None else datetime.now(timezone.utc).astimezone()
        facets = (
            (also_constraining if also_constraining is not None else FacetSet())
            .with_(FacetName.DAY, _DAYS[at.weekday()])
            .with_(FacetName.TIME_BUCKET, to_time_bucket(at).value)
        )
        result = await self._stub.UsualActions(
            contracts.UsualActionsRequest(
                EventStore=self._event_store, Namespace=self._namespace, GroupingKey=scope, Context=dict(facets)
            )
        )
        return _read_patterns(result, "get usual actions at a moment")


def _read_patterns(
    result: contracts.QueryResult_IEnumerable_BehaviorPatternDetailsResponse, operation: str
) -> list[BehaviorPattern]:
    ensure_query_succeeded(result, operation)
    return [
        BehaviorPattern(
            grouping_key=pattern.GroupingKey,
            facets=FacetSet(pattern.Facets),
            occurrences=pattern.Occurrences,
            confidence=pattern.Confidence,
            support=pattern.Support,
            weight=pattern.Weight,
            first_seen=parse_datetime(pattern.FirstSeen.Value),
            last_seen=parse_datetime(pattern.LastSeen.Value),
        )
        for pattern in result.Data
    ]
