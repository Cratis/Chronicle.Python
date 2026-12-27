# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Rehearsals and branches: isolated copies of an event store's namespace.

A **rehearsal** is a long-lived stage inside the production deployment, declared by the application and named, such as
``Staging``. It has its own event store and reads its own read models over production's. A **branch** is a temporary
fork of main or of a rehearsal, started at runtime for long-running work or simulation and held by a lease::

    lease = BranchLease(duration=timedelta(hours=2), grace_period=timedelta(hours=1))
    branch = await event_store.branches.start("Simulation", "run-42", lease)
    simulation = await branch.get_event_store()
    await simulation.event_log.append(book_id, BookAdded(title="Dune"))
    await branch.merge()

Work in a rehearsal through the event store it is seen from::

    await event_store.branches.register_rehearsal("Staging", allow_merge=True)
    staging = await event_store.branches.for_rehearsal("Staging")

Reactors run in rehearsals like they run in production. No reactor runs in a branch unless it opts in for the name of
the branch with :func:`runs_in_branch`.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum
from typing import TYPE_CHECKING, Final, TypeVar

from cratis_chronicle_contracts import branches_pb2 as contracts
from cratis_chronicle_contracts import branches_pb2_grpc
from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from ._wire import ensure_command_succeeded, ensure_query_succeeded, parse_datetime
from .errors import ChronicleError

if TYPE_CHECKING:
    from .connection import ChronicleConnection
    from .event_store import EventStore

    ScopeOpener = Callable[[str, str | None], Awaitable[EventStore]]
    """Opens the event store of the namespace a rehearsal or branch is addressed as, with the branch reactors run in."""

__all__ = [
    "MAIN_ORIGIN",
    "NAMESPACE_SEPARATOR",
    "REHEARSAL_NAME_PATTERN",
    "RESERVED_REHEARSAL_NAMES",
    "Branch",
    "BranchLease",
    "BranchNotFoundError",
    "BranchReference",
    "BranchStatus",
    "Branches",
    "BranchesNotSupportedError",
    "InvalidBranchLeaseError",
    "InvalidRehearsalNameError",
    "ensure_valid_rehearsal_name",
    "is_branch_namespace",
    "is_valid_rehearsal_name",
    "reactor_runs_in_branch",
    "rehearsal_namespace",
    "runs_in_branch",
]

#: What a branch of production reports as its origin.
MAIN_ORIGIN: Final = "Main"

#: The pattern every rehearsal name matches: a letter followed by at most 31 letters, digits and dashes.
REHEARSAL_NAME_PATTERN: Final = "^[A-Za-z][A-Za-z0-9-]{0,31}$"

#: The names no rehearsal can have, compared ignoring case. The absence of a rehearsal means production.
RESERVED_REHEARSAL_NAMES: Final = ("Production", "Main")

#: Separates a namespace from its rehearsal and branch in the namespace they are addressed as.
NAMESPACE_SEPARATOR: Final = "~"

_REHEARSAL_NAME = re.compile(REHEARSAL_NAME_PATTERN)
_RUNS_IN_BRANCHES = "__chronicle_runs_in_branches__"

C = TypeVar("C", bound=type)


class InvalidRehearsalNameError(ChronicleError):
    """A rehearsal name does not follow the rules for rehearsal names, or is reserved."""

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(
            f"'{name}' is not a valid rehearsal name. A rehearsal name starts with a letter, holds at most 32 letters, "
            f"digits and dashes, and is neither 'Production' nor 'Main'"
        )


class InvalidBranchLeaseError(ChronicleError):
    """A branch lease has no positive duration or grace period."""

    def __init__(self, lease: BranchLease) -> None:
        self.lease = lease
        super().__init__(
            f"A branch lease needs a positive duration and grace period, not {lease.duration} and {lease.grace_period}"
        )


class BranchNotFoundError(ChronicleError):
    """The kernel does not know the branch it was asked about."""

    def __init__(self, name: str, branch_id: str) -> None:
        self.name = name
        self.branch_id = branch_id
        super().__init__(f"There is no branch '{name}' with the id '{branch_id}'")


class BranchesNotSupportedError(ChronicleError):
    """The event store was not opened through a client, so it cannot open the event store of a rehearsal or branch."""

    def __init__(self) -> None:
        super().__init__(
            "Working with rehearsals and branches needs an event store from ChronicleClient.get_event_store"
        )


def is_valid_rehearsal_name(value: str | None) -> bool:
    """Whether ``value`` is a valid rehearsal name."""
    if not value or _REHEARSAL_NAME.fullmatch(value) is None:
        return False
    return all(value.casefold() != reserved.casefold() for reserved in RESERVED_REHEARSAL_NAMES)


def ensure_valid_rehearsal_name(value: str) -> str:
    """Return ``value`` when it is a valid rehearsal name; raise :class:`InvalidRehearsalNameError` otherwise."""
    if not is_valid_rehearsal_name(value):
        raise InvalidRehearsalNameError(value)
    return value


def rehearsal_namespace(namespace: str, rehearsal: str) -> str:
    """The namespace a rehearsal of ``namespace`` is addressed as: ``{namespace}~{rehearsal in lowercase}``."""
    return f"{namespace}{NAMESPACE_SEPARATOR}{ensure_valid_rehearsal_name(rehearsal).lower()}"


def is_branch_namespace(namespace: str) -> bool:
    """Whether ``namespace`` addresses a branch: ``{namespace}~{main or rehearsal}~{branch}``."""
    return len(namespace.split(NAMESPACE_SEPARATOR)) == 3


@dataclass(frozen=True, slots=True)
class BranchReference:
    """A branch: its name and the identifier the application supplied."""

    name: str
    id: str


@dataclass(frozen=True, slots=True)
class BranchLease:
    """The lease a branch is held by. Both are required: there is no default and no upper limit.

    A branch is warned about during the last fifth of its lease, is read-only once the lease ran out, and can still be
    renewed or merged until the grace period ends; then it is purged.
    """

    duration: timedelta
    grace_period: timedelta

    def ensure_valid(self) -> BranchLease:
        """Return the lease when it is usable; raise :class:`InvalidBranchLeaseError` otherwise."""
        if self.duration <= timedelta(0) or self.grace_period <= timedelta(0):
            raise InvalidBranchLeaseError(self)
        return self


class BranchStatus(IntEnum):
    """The statuses a branch moves through during its lifetime. Values match the wire contract."""

    ACTIVE = 0
    """The branch is in use and its lease is not close to running out."""
    EXPIRING = 1
    """The lease is close to running out; the branch is still writable."""
    EXPIRED = 2
    """The lease ran out. The branch is read-only and can still be renewed until the grace period ends."""
    MERGED = 3
    """The branch was merged into its origin and has ended."""
    DISCARDED = 4
    """The branch was discarded on purpose and has ended."""
    PURGED = 5
    """The grace period after expiry ran out and the branch's data was removed."""


def runs_in_branch(*names: str) -> Callable[[C], C]:
    """Opt a reactor in to running in every branch with one of ``names``.

    Reactors run in rehearsals like they run in production, but a branch is for trying things out without effects, so
    no reactor runs in a branch unless it opts in for the name of the branch. It is not inherited by subclasses::

        @runs_in_branch("Simulation")
        @reactor
        class Notifications: ...
    """

    def decorate(cls: C) -> C:
        existing: frozenset[str] = cls.__dict__.get(_RUNS_IN_BRANCHES, frozenset())
        setattr(cls, _RUNS_IN_BRANCHES, existing | frozenset(names))
        return cls

    return decorate


def reactor_runs_in_branch(cls: type, branch: str) -> bool:
    """Whether the reactor ``cls`` opted in to running in branches named ``branch``."""
    return branch in cls.__dict__.get(_RUNS_IN_BRANCHES, frozenset())


_TICKS_PER_MICROSECOND = 10

_SCALES: Final = {
    bcl_pb2.DAYS: timedelta(days=1),
    bcl_pb2.HOURS: timedelta(hours=1),
    bcl_pb2.MINUTES: timedelta(minutes=1),
    bcl_pb2.SECONDS: timedelta(seconds=1),
    bcl_pb2.MILLISECONDS: timedelta(milliseconds=1),
}


def _to_bcl_timespan(value: timedelta) -> bcl_pb2.TimeSpan:
    ticks = (value // timedelta(microseconds=1)) * _TICKS_PER_MICROSECOND
    return bcl_pb2.TimeSpan(value=ticks, scale=bcl_pb2.TICKS)


def _from_bcl_timespan(value: bcl_pb2.TimeSpan) -> timedelta:
    if value.scale == bcl_pb2.TICKS:
        return timedelta(microseconds=value.value / _TICKS_PER_MICROSECOND)
    if value.scale == bcl_pb2.MINMAX:
        return timedelta.max if value.value > 0 else timedelta.min
    return value.value * _SCALES[value.scale]


class Branch:
    """A handle to a branch, describing it as it was when the handle was obtained.

    :meth:`renew`, :meth:`discard` and :meth:`merge` return a handle describing the branch afterwards.
    """

    def __init__(self, branches: Branches, information: contracts.BranchInformationResponse) -> None:
        self._branches = branches
        self.name: str = information.Name
        self.id: str = information.Id
        self.origin: str = information.Origin
        """What the branch was started from: ``Main`` or the name of a rehearsal."""
        self.fork_point: int = information.ForkPoint
        """The sequence number of the origin's event log tail when the branch was started."""
        self.tags: tuple[str, ...] = tuple(information.Tags)
        self.lease = BranchLease(
            _from_bcl_timespan(information.LeaseDuration), _from_bcl_timespan(information.GracePeriod)
        )
        self.status = BranchStatus(int(information.Status))
        self.started: datetime | None = parse_datetime(information.Started.Value)
        self.lease_expires: datetime | None = parse_datetime(information.LeaseExpires.Value)
        self.namespace: str = information.Namespace
        """The namespace the branch is addressed as."""

    def __repr__(self) -> str:
        return f"Branch(name='{self.name}', id='{self.id}', origin='{self.origin}', status={self.status.name})"

    @property
    def reference(self) -> BranchReference:
        """The :class:`BranchReference` events appended in the branch carry."""
        return BranchReference(self.name, self.id)

    async def renew(self) -> Branch:
        """Renew the lease, which also makes an expired branch writable again."""
        return await self._branches._renew(self.name, self.id)

    async def discard(self) -> Branch:
        """Discard the branch on purpose."""
        return await self._branches._discard(self.name, self.id)

    async def merge(self, events: Iterable[int] | None = None) -> Branch:
        """Merge the branch into its origin, which ends it. An expired branch can still be merged in its grace period.

        ``events`` are the sequence numbers of the branch's events to merge; leave it out to merge all of them.
        Merging appends the events to the origin with a reference to the event each came from and never changes what
        the origin already has. It is rejected as a whole when the origin changed an event source after the branch
        last saw it.
        """
        return await self._branches._merge(self.name, self.id, events)

    async def get_event_store(self) -> EventStore:
        """The event store as seen from within the branch.

        Its event sequences append to the branch, and its read models read the branch's own read models over those of
        its origin. Only reactors marked with :func:`runs_in_branch` for the name of the branch run in it.
        """
        return await self._branches._open(self.namespace, self.name)


class Branches:
    """The rehearsals and branches of the namespace an event store is connected to."""

    def __init__(
        self, connection: ChronicleConnection, event_store: str, namespace: str, open_scope: ScopeOpener | None = None
    ) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace
        self._open_scope = open_scope

    @property
    def _stub(self) -> branches_pb2_grpc.BranchesStub:
        return self._connection.stub(branches_pb2_grpc.BranchesStub)

    async def register_rehearsal(self, rehearsal: str, *, allow_merge: bool = False) -> None:
        """Register a rehearsal the application declared, with its merge setting; merging is off unless opted in."""
        ensure_valid_rehearsal_name(rehearsal)
        result = await self._stub.RegisterRehearsal(
            contracts.RegisterRehearsalRequest(
                EventStore=self._event_store, Namespace=self._namespace, Rehearsal=rehearsal, AllowMerge=allow_merge
            )
        )
        ensure_command_succeeded(result, f"register the rehearsal '{rehearsal}'")

    async def start(
        self,
        name: str,
        branch_id: str,
        lease: BranchLease,
        *,
        rehearsal: str | None = None,
        tags: Iterable[str] = (),
    ) -> Branch:
        """Start a branch of main, or of ``rehearsal``, and return it.

        ``name`` says what kind of work the branch holds, such as ``Simulation``; ``branch_id`` gets it back later.
        The lease is required; there is no default.
        """
        lease.ensure_valid()
        origin = MAIN_ORIGIN if rehearsal is None else ensure_valid_rehearsal_name(rehearsal)
        result = await self._stub.StartBranch(
            contracts.StartBranchRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                Name=name,
                Id=branch_id,
                Origin=origin,
                Tags=list(tags),
                LeaseDuration=_to_bcl_timespan(lease.duration),
                GracePeriod=_to_bcl_timespan(lease.grace_period),
            )
        )
        ensure_command_succeeded(result, f"start the branch '{name}' with the id '{branch_id}'")
        return await self._get_required(name, branch_id)

    async def get(self, name: str, branch_id: str) -> Branch | None:
        """The branch ``name`` with the id ``branch_id``, or ``None`` if there is none."""
        result = await self._stub.GetBranch(
            contracts.GetBranchRequest(EventStore=self._event_store, Namespace=self._namespace, Name=name, Id=branch_id)
        )
        ensure_query_succeeded(result, f"get the branch '{name}' with the id '{branch_id}'")
        return Branch(self, result.Data) if result.HasField("Data") else None

    async def get_open(self, name: str) -> list[Branch]:
        """The branches named ``name`` that are active, expiring or expired."""
        result = await self._stub.GetOpenBranches(
            contracts.GetOpenBranchesRequest(EventStore=self._event_store, Namespace=self._namespace, Name=name)
        )
        ensure_query_succeeded(result, f"get the open branches named '{name}'")
        return [Branch(self, branch) for branch in result.Data if branch.Kind == contracts.Branch]

    async def for_rehearsal(self, rehearsal: str) -> EventStore:
        """The event store as seen from within ``rehearsal``.

        Appends go to the rehearsal, and read models read the rehearsal's own read models over production's. The first
        append registers the rehearsal when the application has not registered it.
        """
        return await self._open(rehearsal_namespace(self._namespace, rehearsal), None)

    async def merge_rehearsal(self, rehearsal: str, events: Iterable[int] | None = None) -> None:
        """Merge ``rehearsal`` into production, which deletes the rehearsal.

        Only a rehearsal registered with ``allow_merge=True`` can be merged; its next use starts it again, fresh and
        empty. ``events`` are the sequence numbers of the events in the rehearsal's event log to merge; leave it out to
        merge every event of every event sequence. Merging is rejected as a whole when production changed an event
        source after the rehearsal last saw it.
        """
        ensure_valid_rehearsal_name(rehearsal)
        result = await self._stub.MergeRehearsal(
            contracts.MergeRehearsalRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                Rehearsal=rehearsal,
                SequenceNumbers=list(events or ()),
            )
        )
        ensure_command_succeeded(result, f"merge the rehearsal '{rehearsal}'")

    async def _renew(self, name: str, branch_id: str) -> Branch:
        result = await self._stub.RenewBranch(
            contracts.RenewBranchRequest(
                EventStore=self._event_store, Namespace=self._namespace, Name=name, Id=branch_id
            )
        )
        ensure_command_succeeded(result, f"renew the branch '{name}' with the id '{branch_id}'")
        return await self._get_required(name, branch_id)

    async def _discard(self, name: str, branch_id: str) -> Branch:
        result = await self._stub.DiscardBranch(
            contracts.DiscardBranchRequest(
                EventStore=self._event_store, Namespace=self._namespace, Name=name, Id=branch_id
            )
        )
        ensure_command_succeeded(result, f"discard the branch '{name}' with the id '{branch_id}'")
        return await self._get_required(name, branch_id)

    async def _merge(self, name: str, branch_id: str, events: Iterable[int] | None) -> Branch:
        result = await self._stub.MergeBranch(
            contracts.MergeBranchRequest(
                EventStore=self._event_store,
                Namespace=self._namespace,
                Name=name,
                Id=branch_id,
                SequenceNumbers=list(events or ()),
            )
        )
        ensure_command_succeeded(result, f"merge the branch '{name}' with the id '{branch_id}'")
        return await self._get_required(name, branch_id)

    async def _open(self, namespace: str, branch: str | None) -> EventStore:
        if self._open_scope is None:
            raise BranchesNotSupportedError()
        return await self._open_scope(namespace, branch)

    async def _get_required(self, name: str, branch_id: str) -> Branch:
        branch = await self.get(name, branch_id)
        if branch is None:
            raise BranchNotFoundError(name, branch_id)
        return branch
