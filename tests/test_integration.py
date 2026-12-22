# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""End-to-end checks against a Chronicle development kernel.

Run with ``CHRONICLE_CONNECTION_STRING=chronicle://localhost:35000 pytest -m integration`` against
``cratis/chronicle:<version>-development``. Each test uses its own event store, so tests do not share state.
"""

import asyncio
import dataclasses
import os
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, TypeVar

import pytest
from cratis_chronicle_contracts import eventtypes_pb2, eventtypes_pb2_grpc

from cratis_chronicle import (
    AppendOutcome,
    Artifacts,
    ChronicleClient,
    ConcurrencyScope,
    ConstraintBuilder,
    EventContext,
    EventGenerationDelivery,
    EventStreamDefinition,
    MigrationBuilder,
    NamedTag,
    ObserverRunningState,
    ProjectionBuilder,
    ReadModelChangeType,
    constraint,
    correlation,
    event_source,
    event_type,
    event_type_migration,
    parse_connection_string,
    projection,
    reactor,
    read_model,
    reducer,
    tag,
)
from cratis_chronicle._wire import ensure_command_succeeded
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.schemas import json_schema_text

CONNECTION_STRING = os.environ.get("CHRONICLE_CONNECTION_STRING")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not CONNECTION_STRING, reason="CHRONICLE_CONNECTION_STRING names no kernel"),
]
T = TypeVar("T")


@event_type(id="it-account-opened")
@dataclass
class AccountOpened:
    owner: str
    number: str


@event_type(id="it-money-deposited")
@dataclass
class MoneyDeposited:
    amount: int


@event_type(id="it-customer-registered")
@dataclass
class CustomerRegisteredV1:
    full_name: str


@event_type(id="it-customer-registered", generation=2)
@dataclass
class CustomerRegistered:
    first_name: str
    last_name: str


@event_type_migration(CustomerRegistered, CustomerRegisteredV1)
class CustomerRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.split("first_name", "full_name", " ", 0).split("last_name", "full_name", " ", 1)

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("full_name", " ", "first_name", "last_name")


@dataclass
class Balance:
    owner: str = ""
    amount: int = 0


@dataclass
class AccountSummary:
    owner: str = ""
    deposits: int = 0


@reducer(Balance, id="it-balance")
class BalanceReducer:
    def opened(self, event: AccountOpened, current: Balance | None) -> Balance:
        return Balance(owner=event.owner)

    def deposited(self, event: MoneyDeposited, current: Balance | None) -> Balance | None:
        return dataclasses.replace(current, amount=current.amount + event.amount) if current else None


@read_model(passive=True)
@dataclass
class PassiveBalance:
    amount: int


@reducer(PassiveBalance, id="it-passive-balance")
class PassiveBalanceReducer:
    def deposited(self, event: MoneyDeposited, current: PassiveBalance | None) -> PassiveBalance:
        return PassiveBalance((current.amount if current else 0) + event.amount)


@projection(AccountSummary, id="it-account-summary")
class AccountSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(AccountOpened).set("owner")
        builder.from_(MoneyDeposited).increment("deposits")


@constraint
class UniqueAccountNumber:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("it-unique-account-number").on(AccountOpened, "number")


@reactor(id="it-deposits")
class Deposits:
    received: list[tuple[str, int]] = []

    def deposited(self, event: MoneyDeposited, context: EventContext) -> None:
        Deposits.received.append((context.event_source_id, event.amount))


ARTIFACTS = Artifacts.of(
    [AccountOpened, MoneyDeposited, BalanceReducer, AccountSummaryProjection, UniqueAccountNumber, Deposits]
)


async def _eventually(read: Callable[[], Awaitable[T]], accept: Callable[[T], bool], timeout: float = 15.0) -> T:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        value = await read()
        if accept(value) or asyncio.get_running_loop().time() > deadline:
            return value
        await asyncio.sleep(0.2)


async def test_appended_events_reach_the_log_reducers_projections_and_reactors() -> None:
    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=ARTIFACTS) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())

        opened = await store.event_log.append(account, AccountOpened("ada", uuid.uuid4().hex))
        deposited = await store.event_log.append_many(account, [MoneyDeposited(10), MoneyDeposited(5)])

        assert opened.is_success and deposited.is_success
        assert deposited.sequence_numbers == (opened.sequence_number + 1, opened.sequence_number + 2)
        events = await store.event_log.get_for_event_source_id(account)
        assert [event.content for event in events] == [
            AccountOpened("ada", events[0].content.number),
            MoneyDeposited(10),
            MoneyDeposited(5),
        ]
        assert await store.event_log.has_events_for(account)

        def read(model: type[Any]) -> Callable[[], Awaitable[Any]]:
            return lambda: store.read_models.get_instance_by_key(model, account)

        assert await _eventually(read(Balance), lambda b: b is not None and b.amount == 15) == Balance("ada", 15)
        assert await _eventually(read(AccountSummary), lambda s: s is not None and s.deposits == 2) == AccountSummary(
            "ada", 2
        )
        received = await _eventually(
            lambda: asyncio.sleep(0, [r for r in Deposits.received if r[0] == account]), lambda r: len(r) == 2
        )
        assert received == [(account, 10), (account, 5)]


async def test_passive_balance_replays_only_the_requested_account() -> None:
    assert CONNECTION_STRING
    artifacts = Artifacts.of([MoneyDeposited, PassiveBalanceReducer])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())

        assert await store.read_models.get_instance_by_key(PassiveBalance, account) is None
        (await store.event_log.append(account, MoneyDeposited(10))).raise_if_failed()
        (await store.event_log.append(str(uuid.uuid4()), MoneyDeposited(20))).raise_if_failed()
        assert await store.read_models.get_instance_by_key(PassiveBalance, account) == PassiveBalance(10)
        (await store.event_log.append(account, MoneyDeposited(7))).raise_if_failed()
        assert await store.read_models.get_instance_by_key(PassiveBalance, account) == PassiveBalance(17)


async def test_read_model_queries_return_current_instances_and_key_history() -> None:
    assert CONNECTION_STRING
    artifacts = Artifacts.of([AccountOpened, MoneyDeposited, AccountSummaryProjection])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())

        opened = AccountOpened("ada", uuid.uuid4().hex)
        deposited = MoneyDeposited(10)
        with correlation() as opening:
            (await store.event_log.append(account, opened)).raise_if_failed()
        with correlation() as deposit:
            (await store.event_log.append(account, deposited)).raise_if_failed()

        expected = [AccountSummary("ada", 1)]
        assert (
            await _eventually(
                lambda: store.read_models.get_all_instances(AccountSummary), lambda instances: instances == expected
            )
            == expected
        )
        assert await store.read_models.get_instances(AccountSummary, take=1) == expected

        snapshots = await store.read_models.get_snapshots_by_key(AccountSummary, account)
        assert [snapshot.instance for snapshot in snapshots] == [AccountSummary("ada"), *expected]
        assert [snapshot.correlation_id for snapshot in snapshots] == [opening, deposit]
        assert [[event.content for event in snapshot.events] for snapshot in snapshots] == [[opened], [deposited]]


async def test_observe_and_watch_follow_a_materialized_projection() -> None:
    assert CONNECTION_STRING
    artifacts = Artifacts.of([AccountOpened, MoneyDeposited, AccountSummaryProjection])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        (await store.event_log.append(account, AccountOpened("ada", uuid.uuid4().hex))).raise_if_failed()
        assert await _eventually(
            lambda: store.read_models.get_instance_by_key(AccountSummary, account),
            lambda instance: instance is not None,
        ) == AccountSummary("ada")

        async def check_updates() -> None:
            async with (
                store.read_models.observe(AccountSummary) as collections,
                store.read_models.watch(AccountSummary) as changes,
            ):
                assert await anext(collections) == [AccountSummary("ada")]
                with correlation() as deposit:
                    result = await store.event_log.append(account, MoneyDeposited(10))
                result.raise_if_failed()

                change = await anext(changes)
                assert change.model_key == account
                assert change.change_type == ReadModelChangeType.MODIFIED
                assert change.instance == AccountSummary("ada", 1)
                assert change.event_sequence_number == result.sequence_number
                assert change.correlation_id == deposit

                async for collection in collections:
                    if collection == [change.instance]:
                        break
                else:
                    pytest.fail("The observation ended before the collection reflected the deposit")

        await asyncio.wait_for(check_updates(), timeout=15)


async def test_reactor_state_reports_progress_after_processing_an_event() -> None:
    assert CONNECTION_STRING
    artifacts = Artifacts.of([MoneyDeposited, Deposits])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        appended = await store.event_log.append(account, MoneyDeposited(10))
        assert appended.is_success
        received = await _eventually(lambda: asyncio.sleep(0, [r for r in Deposits.received if r[0] == account]), bool)
        assert received == [(account, 10)]

        state = await _eventually(
            lambda: store.observers.get_state("it-deposits"),
            lambda state: state.next_event_sequence_number == appended.sequence_number + 1,
        )

        assert state.id == "it-deposits"
        assert state.running_state is ObserverRunningState.ACTIVE and state.is_subscribed
        assert state.last_handled_event_sequence_number == appended.sequence_number
        assert state.next_event_sequence_number == appended.sequence_number + 1


async def test_appended_event_is_upcast_for_a_generation_two_reactor() -> None:
    assert CONNECTION_STRING
    received: asyncio.Queue[tuple[CustomerRegistered, EventContext]] = asyncio.Queue()
    source_id = str(uuid.uuid4())

    @reactor(id="it-registered-customers", generation_delivery=EventGenerationDelivery.PINNED)
    class RegisteredCustomers:
        def registered(self, event: CustomerRegistered, context: EventContext) -> None:
            if context.event_source_id == source_id:
                received.put_nowait((event, context))

    artifacts = Artifacts.of(
        [CustomerRegisteredV1, CustomerRegistered, CustomerRegisteredMigration, RegisteredCustomers]
    )
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        (await store.event_log.append(source_id, CustomerRegisteredV1("Ada Lovelace"))).raise_if_failed()

        event, context = await asyncio.wait_for(received.get(), timeout=15)
        # Pinned delivers the generation the reactor registered for, not the one the event was appended in.
        assert event == CustomerRegistered("Ada", "Lovelace")
        assert context.appended_generation == 1
        assert context.event_type.generation == 2


async def test_appended_event_reaches_a_compatibility_reactor_in_the_latest_generation() -> None:
    assert CONNECTION_STRING
    received: asyncio.Queue[tuple[CustomerRegistered, EventContext]] = asyncio.Queue()
    source_id = str(uuid.uuid4())

    @reactor(id="it-registered-customers-compatibility")
    class RegisteredCustomersCompatibility:
        def registered(self, event: CustomerRegistered, context: EventContext) -> None:
            if context.event_source_id == source_id:
                received.put_nowait((event, context))

    artifacts = Artifacts.of(
        [CustomerRegisteredV1, CustomerRegistered, CustomerRegisteredMigration, RegisteredCustomersCompatibility]
    )
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        (await store.event_log.append(source_id, CustomerRegisteredV1("Ada Lovelace"))).raise_if_failed()

        event, context = await asyncio.wait_for(received.get(), timeout=15)
        # Compatibility keeps today's behaviour: the latest generation's content, migrated at append time.
        assert event == CustomerRegistered("Ada", "Lovelace")
        assert context.event_type.generation == 2


async def test_pinned_reactor_receives_an_event_with_its_appended_generation() -> None:
    assert CONNECTION_STRING
    received: asyncio.Queue[tuple[MoneyDeposited, EventContext]] = asyncio.Queue()

    @reactor(id="it-pinned-deposits", generation_delivery=EventGenerationDelivery.PINNED)
    class PinnedDeposits:
        def deposited(self, event: MoneyDeposited, context: EventContext) -> None:
            received.put_nowait((event, context))

    artifacts = Artifacts.of([MoneyDeposited, PinnedDeposits])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())

        appended = await store.event_log.append(account, MoneyDeposited(10))

        assert appended.is_success
        event, context = await asyncio.wait_for(received.get(), timeout=15)
        assert event == MoneyDeposited(10)
        assert context.event_source_id == account
        assert context.appended_generation == 1
        assert context.event_type.generation == 1


async def test_append_once_reuses_the_sequence_number_without_writing_a_duplicate() -> None:
    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=ARTIFACTS) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        deposit = MoneyDeposited(10)

        first = await store.event_log.append_once(account, deposit, "first-deposit")
        retry = await store.event_log.append_once(account, deposit, "first-deposit")

        assert first.is_success and first.outcome is AppendOutcome.COMMITTED
        assert retry.is_success and retry.outcome is AppendOutcome.ALREADY_APPENDED
        assert retry.sequence_number == first.sequence_number
        log = await store.event_log.get_for_event_source_id(account)
        assert [event.context.sequence_number for event in log] == [first.sequence_number]
        assert [event.content for event in log] == [deposit]


async def test_static_event_tags_are_read_back_in_the_event_context() -> None:
    @tag("funding")
    @event_type(id="it-initial-deposit")
    @dataclass
    class InitialDeposit:
        amount: int

    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of([InitialDeposit])) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())

        result = await store.event_log.append(account, InitialDeposit(10))
        result.raise_if_failed()
        (event,) = await store.event_log.get_for_event_source_id(account)

        assert "funding" in event.context.tags


async def test_appending_through_an_event_source_definition_is_read_back_with_its_source() -> None:
    @event_source(streams=(EventStreamDefinition("Transactions"),))
    class AccountEventSource:
        pass

    assert CONNECTION_STRING
    artifacts = Artifacts.of([AccountEventSource, MoneyDeposited])
    async with ChronicleClient(CONNECTION_STRING, artifacts=artifacts) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        legacy_account = str(uuid.uuid4())

        result = await store.event_log.append(
            account,
            MoneyDeposited(10),
            event_source=AccountEventSource,
            event_stream="Transactions",
            event_stream_id="2025",
        )
        result.raise_if_failed()
        legacy_result = await store.event_log.append(legacy_account, MoneyDeposited(20))
        legacy_result.raise_if_failed()
        (routed,) = await store.event_log.get_for_event_source_id(account)
        (legacy,) = await store.event_log.get_for_event_source_id(legacy_account)

        assert routed.context.event_source == "Account"
        assert routed.context.event_source_type == "Account"
        assert routed.context.event_stream_type == "Transactions"
        assert legacy.context.event_source is None


async def test_older_events_receive_the_default_of_a_field_added_in_place() -> None:
    @event_type(id="it-deposit-currency")
    @dataclass(frozen=True)
    class OriginalDeposit:
        amount: int

    @event_type(id="it-deposit-currency")
    @dataclass(frozen=True)
    class DepositWithCurrency:
        amount: int
        currency: str = "NOK"

    assert CONNECTION_STRING
    store_name = f"python-it-{uuid.uuid4().hex[:12]}"
    account = str(uuid.uuid4())
    async with ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of([OriginalDeposit])) as client:
        store = await client.get_event_store(store_name)
        (await store.event_log.append(account, OriginalDeposit(10))).raise_if_failed()
        await store.event_types.register(DepositWithCurrency)

        # Without a local event class, a Python constructor default cannot mask missing wire data.
        async with ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of([])) as reader:
            read_store = await reader.get_event_store(store_name)
            (event,) = await read_store.event_log.get_for_event_source_id(account)
            assert event.content == {"amount": 10, "currency": "NOK"}

        await store.event_types.register(OriginalDeposit)


async def test_registration_without_default_proposals_works_before_and_after_one_with_proposals() -> None:
    @event_type(id="it-legacy-deposit")
    @dataclass(frozen=True)
    class DepositWithCurrency:
        amount: int
        currency: str = "NOK"

    assert CONNECTION_STRING
    store_name = f"python-it-{uuid.uuid4().hex[:12]}"
    schema = json_schema_text(DepositWithCurrency)
    legacy_request = eventtypes_pb2.RegisterEventTypesRequest(
        EventStore=store_name,
        Types=[
            eventtypes_pb2.EventTypeRegistration(
                EventStore=store_name,
                Type=eventtypes_pb2.EventType(Id="it-legacy-deposit", Generation=1),
                Schema=schema,
                Generations=[eventtypes_pb2.EventTypeGenerationDefinition(Generation=1, Schema=schema)],
            )
        ],
    )

    async with ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of([])) as client:
        store = await client.get_event_store(store_name)
        legacy = ChronicleConnection(parse_connection_string(CONNECTION_STRING))
        await legacy.open()
        try:
            register_legacy = legacy.stub(eventtypes_pb2_grpc.EventTypesStub).RegisterEventTypes
            ensure_command_succeeded(await register_legacy(legacy_request, timeout=10), "register event types")
            await store.event_types.register(DepositWithCurrency)
            ensure_command_succeeded(await register_legacy(legacy_request, timeout=10), "register event types")
        finally:
            await legacy.close()


async def test_named_event_tags_are_read_back_in_the_event_context() -> None:
    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=ARTIFACTS) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        named_tag = NamedTag("channel", "branch")

        result = await store.event_log.append(account, MoneyDeposited(10), tags=["funding"], named_tags=[named_tag])
        result.raise_if_failed()
        (event,) = await store.event_log.get_for_event_source_id(account)

        assert event.context.named_tags == (named_tag,)
        assert "funding" in event.context.tags


async def test_append_many_once_commits_only_the_new_events_in_a_retry_batch() -> None:
    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=ARTIFACTS) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        account = str(uuid.uuid4())
        first_deposit = (MoneyDeposited(10), "deposit-1")
        second_deposit = (MoneyDeposited(5), "deposit-2")
        third_deposit = (MoneyDeposited(3), "deposit-3")

        first = await store.event_log.append_many_once(account, [first_deposit, second_deposit])
        retry = await store.event_log.append_many_once(account, [second_deposit, third_deposit])

        assert first.is_success and first.outcomes == (AppendOutcome.COMMITTED, AppendOutcome.COMMITTED)
        assert retry.is_success and retry.outcomes == (AppendOutcome.ALREADY_APPENDED, AppendOutcome.COMMITTED)
        assert retry.sequence_numbers[0] == first.sequence_numbers[1]
        log = await store.event_log.get_for_event_source_id(account)
        assert tuple(event.context.sequence_number for event in log) == (
            *first.sequence_numbers,
            retry.sequence_numbers[1],
        )
        assert [event.content for event in log] == [first_deposit[0], second_deposit[0], third_deposit[0]]


async def test_constraints_and_concurrency_scopes_refuse_appends() -> None:
    assert CONNECTION_STRING
    async with ChronicleClient(CONNECTION_STRING, artifacts=ARTIFACTS) as client:
        store = await client.get_event_store(f"python-it-{uuid.uuid4().hex[:12]}")
        number = uuid.uuid4().hex
        account = str(uuid.uuid4())

        await store.event_log.append(account, AccountOpened("ada", number))
        duplicate = await store.event_log.append(str(uuid.uuid4()), AccountOpened("bob", number))
        tail = await store.event_log.get_tail_sequence_number(event_source_id=account)
        first = await store.event_log.append(account, MoneyDeposited(1), concurrency_scope=ConcurrencyScope(tail))
        stale = await store.event_log.append(account, MoneyDeposited(1), concurrency_scope=ConcurrencyScope(tail))

        assert [violation.constraint_name for violation in duplicate.constraint_violations] == [
            "it-unique-account-number"
        ]
        assert first.is_success
        assert not stale.is_success and stale.concurrency_violations
