# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from dataclasses import dataclass
from enum import Enum
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from cratis_chronicle import (
    Artifacts,
    EventStore,
    InvalidArtifactError,
    MigrationBuilder,
    ValueMapBuilder,
    concept,
    event_type,
    event_type_migration,
    parse_connection_string,
)
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.schemas import json_schema_text


@event_type(id="customer-registered")
@dataclass(frozen=True)
class CustomerRegisteredV1:
    full_name: str


@event_type(id="customer-registered", generation=2)
@dataclass(frozen=True)
class CustomerRegistered:
    first_name: str
    last_name: str


@concept
@dataclass(frozen=True)
class TierId:
    value: int


class Tier(Enum):
    STANDARD = 10


class PreviousTier(Enum):
    UNKNOWN = 0
    DEFAULT = 1


@dataclass(frozen=True)
class Preferences:
    tier_id: TierId
    default_tier: Tier


@event_type_migration(CustomerRegistered, CustomerRegisteredV1)
class CustomerRegisteredMigration:
    def __init__(self, separator: str = " ") -> None:
        self.separator = separator

    def map_values(self, builder: ValueMapBuilder) -> None:
        builder.for_property(
            "account_tier",
            "legacy_tier",
            ((PreviousTier.UNKNOWN, Tier.STANDARD), (PreviousTier.DEFAULT, Tier.STANDARD)),
        ).for_property("postal_code", "zip_code", {"old": "new"})

    def upcast(self, builder: MigrationBuilder) -> None:
        (
            builder.split("first_name", "full_name", self.separator, 0)
            .split("last_name", "full_name", self.separator, 1)
            .default_value("postal_code", "unlisted")  # Replaces the shared map, in its original position.
            .renamed_from("new_addresses[].postal_code", "old_addresses[].zip_code")
            .default_value("preferences", Preferences(TierId(42), Tier.STANDARD))
            .map_values("contact_label", "previous_label", {"H": "home"})
        )

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("full_name", self.separator, "first_name", "last_name")


@pytest.fixture
def registration(monkeypatch: pytest.MonkeyPatch) -> tuple[EventStore, AsyncMock]:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    register = AsyncMock(return_value=SimpleNamespace(IsAuthorized=True, ExceptionMessages=[], ValidationResults=[]))
    monkeypatch.setattr(connection, "stub", lambda _: SimpleNamespace(RegisterEventTypes=register))
    return EventStore(connection, "customers"), register


async def test_sends_compact_migration_documents_including_shared_maps_and_overrides(
    registration: tuple[EventStore, AsyncMock],
) -> None:
    store, register = registration
    artifacts = Artifacts.of(
        [CustomerRegistered, CustomerRegisteredMigration, CustomerRegisteredV1],
        instance_factory=lambda cls: cls("|"),
    )
    assert CustomerRegisteredMigration in Artifacts.discover().migrations

    await store.register(artifacts)

    register.assert_awaited_once()
    request = register.await_args.args[0]
    assert request.EventStore == "customers"
    assert not request.DisableValidation
    (event,) = request.Types
    assert (event.Type.Id, event.Type.Generation, event.Schema) == (
        "customer-registered",
        2,
        json_schema_text(CustomerRegistered),
    )
    assert [(item.Generation, item.Schema) for item in event.Generations] == [
        (1, json_schema_text(CustomerRegisteredV1)),
        (2, json_schema_text(CustomerRegistered)),
    ]
    (migration,) = event.Migrations
    assert (migration.FromGeneration, migration.ToGeneration) == (1, 2)
    assert not migration.Operations
    assert migration.UpcastJmesPath == (
        '{"accountTier":{"$mapValues":{"source":"legacyTier","mappings":[{"from":0,"to":10},{"from":1,"to":10}]}},'
        '"postalCode":{"$defaultValue":"unlisted"},'
        '"firstName":{"$split":{"source":"fullName","separator":"|","part":0}},'
        '"lastName":{"$split":{"source":"fullName","separator":"|","part":1}},'
        '"newAddresses[].postalCode":{"$rename":"oldAddresses[].zipCode"},'
        '"preferences":{"$defaultValue":{"tierId":42,"defaultTier":10}},'
        '"contactLabel":{"$mapValues":{"source":"previousLabel","mappings":[{"from":"H","to":"home"}]}}}'
    )
    assert migration.DowncastJmesPath == (
        '{"legacyTier":{"$mapValues":{"source":"accountTier","mappings":[{"from":10,"to":0},{"from":10,"to":1}]}},'
        '"zipCode":{"$mapValues":{"source":"postalCode","mappings":[{"from":"new","to":"old"}]}},'
        '"fullName":{"$combine":{"sources":["firstName","lastName"],"separator":"|"}}}'
    )


@pytest.mark.parametrize(
    ("event_class", "real_generation", "missing_generation"),
    [(CustomerRegistered, 2, 1), (CustomerRegisteredV1, 1, 2)],
)
async def test_appends_a_placeholder_after_real_schemas_for_a_missing_endpoint(
    registration: tuple[EventStore, AsyncMock], event_class: type, real_generation: int, missing_generation: int
) -> None:
    store, register = registration

    await store.event_types.register(event_class, migrations=[CustomerRegisteredMigration(" ")])

    (event,) = register.await_args.args[0].Types
    assert event.Type.Generation == real_generation
    assert [(item.Generation, item.Schema) for item in event.Generations] == [
        (real_generation, json_schema_text(event_class)),
        (missing_generation, "{}"),
    ]
    assert [(item.FromGeneration, item.ToGeneration) for item in event.Migrations] == [(1, 2)]


@event_type(generation=2)
class CustomerVerified:
    pass


@event_type(id="customer-registered", generation=3)
class CustomerRegisteredV3:
    pass


@pytest.mark.parametrize("current", [CustomerVerified, CustomerRegisteredV3, object])
def test_refuses_migration_between_incompatible_event_classes(current: type) -> None:
    with pytest.raises(InvalidArtifactError):
        event_type_migration(current, CustomerRegisteredV1)(CustomerRegisteredMigration)


@pytest.mark.parametrize("present_direction", ["upcast", "downcast"])
def test_requires_both_migration_directions_at_decoration(present_direction: str) -> None:
    incomplete = type("IncompleteMigration", (), {present_direction: lambda self, builder: None})
    with pytest.raises(InvalidArtifactError):
        event_type_migration(CustomerRegistered, CustomerRegisteredV1)(incomplete)


async def test_refuses_multiple_migrators_for_the_same_pair(registration: tuple[EventStore, AsyncMock]) -> None:
    store, register = registration

    with pytest.raises(InvalidArtifactError):
        await store.event_types.register(
            CustomerRegistered,
            migrations=[CustomerRegisteredMigration(" "), CustomerRegisteredMigration("|")],
        )

    register.assert_not_awaited()


async def test_refuses_a_migration_without_a_registered_event_class(registration: tuple[EventStore, AsyncMock]) -> None:
    store, register = registration

    with pytest.raises(InvalidArtifactError):
        await store.event_types.register(CustomerVerified, migrations=[CustomerRegisteredMigration(" ")])

    register.assert_not_awaited()


@pytest.mark.parametrize("part", [-1, True, "1"])
def test_refuses_a_split_part_that_is_not_a_non_negative_int(part: object) -> None:
    with pytest.raises(InvalidArtifactError):
        MigrationBuilder().split("first_name", "full_name", " ", part)  # type: ignore[arg-type]


async def test_registers_a_migration_created_as_a_subclass_instance(registration: tuple[EventStore, AsyncMock]) -> None:
    store, register = registration

    class CreatedByAContainer(CustomerRegisteredMigration):
        pass

    await store.event_types.register(CustomerRegistered, migrations=[CreatedByAContainer(" ")])

    [request] = register.await_args.args
    assert [(m.FromGeneration, m.ToGeneration) for m in request.Types[0].Migrations] == [(1, 2)]


@event_type_migration(CustomerRegisteredV3, CustomerRegistered)
class CustomerRegisteredV3Migration:
    def upcast(self, builder: MigrationBuilder) -> None:
        pass

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.default_value("first_name", "").default_value("last_name", "")


async def test_registers_a_two_step_chain_in_generation_order(registration: tuple[EventStore, AsyncMock]) -> None:
    store, register = registration

    await store.event_types.register(
        CustomerRegisteredV3,
        CustomerRegisteredV1,
        CustomerRegistered,
        migrations=[CustomerRegisteredV3Migration(), CustomerRegisteredMigration(" ")],
    )

    (event,) = register.await_args.args[0].Types
    assert event.Type.Generation == 3
    assert [(item.Generation, item.Schema) for item in event.Generations] == [
        (1, json_schema_text(CustomerRegisteredV1)),
        (2, json_schema_text(CustomerRegistered)),
        (3, json_schema_text(CustomerRegisteredV3)),
    ]
    assert [(item.FromGeneration, item.ToGeneration) for item in event.Migrations] == [(1, 2), (2, 3)]
