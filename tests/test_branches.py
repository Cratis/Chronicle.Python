# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""Rehearsals and branches: isolated copies of a namespace, addressed by the namespace the kernel keeps them as."""

from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import branches_pb2 as contracts
from cratis_chronicle_contracts import (
    captures_pb2,
    observation_multiplexed_pb2,
    observation_reactors_pb2,
    observation_reducers_pb2,
    sequences_pb2,
)
from cratis_chronicle_contracts.protobuf_net import bcl_pb2

from cratis_chronicle import (
    Artifacts,
    BranchesNotSupportedError,
    BranchLease,
    BranchReference,
    BranchStatus,
    ChronicleClient,
    ChronicleCommandError,
    EventStore,
    InvalidBranchLeaseError,
    InvalidRehearsalNameError,
    is_valid_rehearsal_name,
    runs_in_branch,
)
from cratis_chronicle.branches import Branches, rehearsal_namespace
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.event_sequences import event_context_from_contract

_LEASE = BranchLease(duration=timedelta(hours=2), grace_period=timedelta(minutes=30))
_TWO_HOURS_IN_TICKS = 2 * 60 * 60 * 10_000_000


def _information(**overrides: Any) -> contracts.BranchInformationResponse:
    information = {
        "Name": "Simulation",
        "Id": "run-42",
        "Kind": contracts.Branch,
        "Origin": "Main",
        "ForkPoint": 17,
        "Tags": ["what-if"],
        "LeaseDuration": bcl_pb2.TimeSpan(value=2, scale=bcl_pb2.HOURS),
        "GracePeriod": bcl_pb2.TimeSpan(value=30, scale=bcl_pb2.MINUTES),
        "Status": contracts.Active,
        "Started": contracts.SerializableDateTimeOffset(Value="2026-01-15T12:30:00.0000000+00:00"),
        "Namespace": "Default~main~a1b2c3d4e5",
    }
    information.update(overrides)
    return contracts.BranchInformationResponse(**information)


_SUCCEEDED = contracts.CommandResult(IsAuthorized=True)
_FOUND = contracts.QueryResult_BranchInformationResponse(IsAuthorized=True, Data=_information())


def _branches(open_scope: Any = None, **calls: Any) -> tuple[Branches, SimpleNamespace]:
    stub = SimpleNamespace(GetBranch=AsyncMock(return_value=_FOUND), **calls)
    connection = Mock(spec=ChronicleConnection)
    connection.stub.return_value = stub
    return Branches(connection, "library", "Default", open_scope), stub


@pytest.mark.parametrize("name", ["Staging", "a", "Partner-Test-2", "A" * 32])
def test_a_rehearsal_name_starts_with_a_letter_and_holds_letters_digits_and_dashes(name: str) -> None:
    assert is_valid_rehearsal_name(name)


@pytest.mark.parametrize(
    "name", ["", "2nd", "-staging", "stag ing", "stag~ing", "A" * 33, "production", "MAIN", "Staging\n", "Production\n"]
)
def test_a_rehearsal_name_is_refused_when_malformed_or_reserved(name: str) -> None:
    assert not is_valid_rehearsal_name(name)


def test_a_rehearsal_is_addressed_as_its_lowercased_name_within_the_namespace() -> None:
    assert rehearsal_namespace("Default", "Staging") == "Default~staging"


@pytest.mark.asyncio
async def test_starting_a_branch_of_main_sends_the_lease_and_returns_the_branch_the_kernel_reports() -> None:
    branches, stub = _branches(StartBranch=AsyncMock(return_value=_SUCCEEDED))

    branch = await branches.start("Simulation", "run-42", _LEASE, tags=["what-if"])

    request = stub.StartBranch.call_args.args[0]
    assert (request.EventStore, request.Namespace, request.Name, request.Id) == (
        "library",
        "Default",
        "Simulation",
        "run-42",
    )
    assert request.Origin == "Main"
    assert list(request.Tags) == ["what-if"]
    assert (request.LeaseDuration.value, request.LeaseDuration.scale) == (_TWO_HOURS_IN_TICKS, bcl_pb2.TICKS)
    assert branch.reference == BranchReference("Simulation", "run-42")
    assert branch.lease == _LEASE
    assert branch.status == BranchStatus.ACTIVE
    assert branch.fork_point == 17
    assert branch.started is not None and branch.started.hour == 12


@pytest.mark.asyncio
async def test_starting_a_branch_of_a_rehearsal_makes_the_rehearsal_its_origin() -> None:
    branches, stub = _branches(StartBranch=AsyncMock(return_value=_SUCCEEDED))

    await branches.start("Simulation", "run-42", _LEASE, rehearsal="Staging")

    assert stub.StartBranch.call_args.args[0].Origin == "Staging"


@pytest.mark.parametrize(
    "lease",
    [BranchLease(timedelta(0), timedelta(minutes=1)), BranchLease(timedelta(hours=1), timedelta(seconds=-1))],
)
@pytest.mark.asyncio
async def test_a_branch_is_not_started_without_a_usable_lease(lease: BranchLease) -> None:
    branches, stub = _branches(StartBranch=AsyncMock(return_value=_SUCCEEDED))

    with pytest.raises(InvalidBranchLeaseError):
        await branches.start("Simulation", "run-42", lease)

    stub.StartBranch.assert_not_awaited()


@pytest.mark.asyncio
async def test_getting_a_branch_the_kernel_does_not_know_returns_none() -> None:
    branches, stub = _branches()
    stub.GetBranch.return_value = contracts.QueryResult_BranchInformationResponse(IsAuthorized=True)

    assert await branches.get("Simulation", "unknown") is None


@pytest.mark.asyncio
async def test_the_open_branches_leave_out_rehearsals() -> None:
    listed = contracts.QueryResult_IEnumerable_BranchInformationResponse(
        IsAuthorized=True, Data=[_information(), _information(Name="Staging", Kind=contracts.Rehearsal)]
    )
    branches, _ = _branches(GetOpenBranches=AsyncMock(return_value=listed))

    assert [branch.name for branch in await branches.get_open("Simulation")] == ["Simulation"]


@pytest.mark.asyncio
async def test_merging_a_branch_sends_the_chosen_events_and_returns_the_branch_afterwards() -> None:
    branches, stub = _branches(MergeBranch=AsyncMock(return_value=_SUCCEEDED))
    branch = await branches.get("Simulation", "run-42")
    assert branch is not None
    stub.GetBranch.return_value = contracts.QueryResult_BranchInformationResponse(
        IsAuthorized=True, Data=_information(Status=contracts.Merged)
    )

    merged = await branch.merge([18, 20])

    request = stub.MergeBranch.call_args.args[0]
    assert (request.Name, request.Id, list(request.SequenceNumbers)) == ("Simulation", "run-42", [18, 20])
    assert merged.status == BranchStatus.MERGED


@pytest.mark.asyncio
async def test_a_refused_rehearsal_merge_raises() -> None:
    refused = contracts.CommandResult(IsAuthorized=True, ExceptionMessages=["merging is not allowed"])
    branches, stub = _branches(MergeRehearsal=AsyncMock(return_value=refused))

    with pytest.raises(ChronicleCommandError, match="merging is not allowed"):
        await branches.merge_rehearsal("Staging", [3])

    request = stub.MergeRehearsal.call_args.args[0]
    assert (request.Rehearsal, list(request.SequenceNumbers)) == ("Staging", [3])


@pytest.mark.asyncio
async def test_a_rehearsal_is_registered_with_its_merge_setting() -> None:
    branches, stub = _branches(RegisterRehearsal=AsyncMock(return_value=_SUCCEEDED))

    await branches.register_rehearsal("Staging", allow_merge=True)

    request = stub.RegisterRehearsal.call_args.args[0]
    assert (request.Namespace, request.Rehearsal, request.AllowMerge) == ("Default", "Staging", True)


@pytest.mark.asyncio
async def test_a_reserved_rehearsal_name_is_refused_before_reaching_the_kernel() -> None:
    branches, stub = _branches(RegisterRehearsal=AsyncMock(return_value=_SUCCEEDED))

    with pytest.raises(InvalidRehearsalNameError):
        await branches.register_rehearsal("Production")

    stub.RegisterRehearsal.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_rehearsal_and_a_branch_open_the_event_store_of_the_namespace_they_are_addressed_as() -> None:
    open_scope = AsyncMock(return_value="scoped")
    branches, _ = _branches(open_scope)
    branch = await branches.get("Simulation", "run-42")
    assert branch is not None

    await branches.for_rehearsal("Staging")
    await branch.get_event_store()

    assert [call.args for call in open_scope.await_args_list] == [
        ("Default~staging", None),
        ("Default~main~a1b2c3d4e5", "Simulation"),
    ]


@pytest.mark.asyncio
async def test_an_event_store_not_opened_through_a_client_cannot_work_in_a_rehearsal() -> None:
    branches, _ = _branches()

    with pytest.raises(BranchesNotSupportedError):
        await branches.for_rehearsal("Staging")


@runs_in_branch("Simulation")
class _OptedIn:
    pass


class _Inheriting(_OptedIn):
    pass


class _Everywhere:
    pass


def _store(namespace: str, branch: str | None) -> EventStore:
    store = EventStore(Mock(spec=ChronicleConnection), "library", namespace, branch=branch)
    store.reactors = Mock(register=AsyncMock())  # type: ignore[assignment]
    return store


@pytest.mark.parametrize(
    ("namespace", "branch", "expected"),
    [
        ("Default", None, [_OptedIn, _Inheriting, _Everywhere]),
        ("Default~staging", None, [_OptedIn, _Inheriting, _Everywhere]),
        ("Default~main~a1b2c3d4e5", "Simulation", [_OptedIn]),
        ("Default~main~a1b2c3d4e5", "Forecast", []),
    ],
)
@pytest.mark.asyncio
async def test_only_reactors_opted_in_for_the_branch_name_run_in_a_branch(
    namespace: str, branch: str | None, expected: list[type]
) -> None:
    store = _store(namespace, branch)

    await store.register(Artifacts(reactors=(_OptedIn, _Inheriting, _Everywhere)))

    registered = [type(call.args[0]) for call in store.reactors.register.await_args_list]  # type: ignore[attr-defined]
    assert registered == expected


@pytest.mark.asyncio
async def test_the_client_opens_a_branch_as_an_event_store_that_knows_its_branch(monkeypatch: Any) -> None:
    ensured: list[str] = []

    async def ensure(store: EventStore) -> None:
        ensured.append(store.namespace)

    monkeypatch.setattr(EventStore, "ensure", ensure)
    monkeypatch.setattr(EventStore, "register", AsyncMock())
    client = ChronicleClient(artifacts=Artifacts())
    client._connected = True
    store = await client.get_event_store("library")
    store.branches._connection = Mock(spec=ChronicleConnection)
    store.branches._connection.stub.return_value = SimpleNamespace(GetBranch=AsyncMock(return_value=_FOUND))

    branch = await store.branches.get("Simulation", "run-42")
    assert branch is not None
    scoped = await branch.get_event_store()

    assert (scoped.name, scoped.namespace, scoped.branch) == ("library", "Default~main~a1b2c3d4e5", "Simulation")
    assert await client.get_event_store("library", "Default~main~a1b2c3d4e5") is scoped
    assert ensured == ["Default", "Default~main~a1b2c3d4e5"]


@pytest.mark.asyncio
async def test_a_rehearsal_or_branch_does_not_ensure_its_namespace() -> None:
    ensure_event_store = AsyncMock(
        return_value=SimpleNamespace(IsAuthorized=True, ExceptionMessages=[], ValidationResults=[])
    )
    ensure_namespace = AsyncMock()
    connection = Mock(spec=ChronicleConnection)
    connection.stub.return_value = SimpleNamespace(
        EnsureEventStore=ensure_event_store, EnsureNamespace=ensure_namespace
    )

    await EventStore(connection, "library", "Default~staging").ensure()

    ensure_event_store.assert_awaited_once()
    ensure_namespace.assert_not_awaited()


@pytest.mark.parametrize(
    "message",
    [
        sequences_pb2.EventContext(Rehearsal="Staging", BranchName="Simulation", BranchId="run-42"),
        *(
            contract.EventContext(Rehearsal="Staging", Branch=contract.BranchReference(Name="Simulation", Id="run-42"))
            for contract in (
                observation_reactors_pb2,
                observation_reducers_pb2,
                observation_multiplexed_pb2,
                captures_pb2,
            )
        ),
    ],
)
def test_the_event_context_carries_the_rehearsal_and_branch_the_event_was_appended_in(message: Any) -> None:
    context = event_context_from_contract(message)

    assert (context.rehearsal, context.branch) == ("Staging", BranchReference("Simulation", "run-42"))


@pytest.mark.parametrize("contract", [sequences_pb2, observation_reactors_pb2])
def test_an_event_in_production_has_no_rehearsal_or_branch(contract: Any) -> None:
    context = event_context_from_contract(contract.EventContext())

    assert (context.rehearsal, context.branch) == (None, None)
