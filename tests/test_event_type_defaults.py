# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from cratis_chronicle import EventStore, concept, event_type, parse_connection_string
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.schemas import json_schema_text
from cratis_chronicle.serialization import serialize, to_json


@concept
@dataclass(frozen=True)
class WarehouseId:
    value: int


class Unit(Enum):
    EACH = "ea"


@event_type(id="order-placed")
@dataclass(frozen=True)
class OriginalOrder:
    currency: str = "USD"


@event_type(id="order-placed", generation=2)
@dataclass(frozen=True)
class PricedOrder:
    warehouse_id: WarehouseId = WarehouseId(42)
    order_unit: Unit = Unit.EACH
    price: Decimal = Decimal("123.456789012345678901")
    order_id: UUID = UUID("e9be9fed-82a7-4b13-828c-7a5ad63526df")
    booked_on: date = date(2026, 3, 14)


@dataclass(frozen=True)
class Address:
    street_name: str = "Unknown"
    alternate: "Address | None" = None


@dataclass(frozen=True)
class Line:
    unit: Unit = Unit.EACH


@event_type(id="order-placed", generation=2)
@dataclass(frozen=True)
class RoutedOrder:
    shipping_address: Address | None
    order_lines: list[Line]
    other_addresses: dict[str, Address]


@concept
@dataclass(frozen=True)
class AllowedQuantities:
    value: set[int]


@dataclass(frozen=True)
class OrderRules:
    limits: list[tuple[dict[str, AllowedQuantities]]]


@event_type(id="order-placed", generation=2)
@dataclass(frozen=True)
class RestrictedOrder:
    quantities: frozenset[int] = frozenset(range(20))
    rules: OrderRules = OrderRules([({"retail": AllowedQuantities(set(range(20)))},)])


class PythonOnlyDefault:
    __annotations__ = {"value": "UnavailableType"}


def _computed_default() -> str:
    pytest.fail("Registration must not run application default factories")


@event_type(id="order-placed", generation=2)
@dataclass(frozen=True)
class OptionalOrder:
    note: str | None = None
    tags: list[str] = field(default_factory=list)
    options: dict[str, str] = field(default_factory=dict)
    codes: set[str] = field(default_factory=set)
    labels: frozenset[str] = field(default_factory=frozenset)
    approvals: tuple[str, ...] = field(default_factory=tuple)
    reference: str = field(default_factory=_computed_default)
    opaque: object = object()
    unresolved: object = PythonOnlyDefault()
    not_a_number: float = float("nan")
    internal: str = field(init=False, default="local")
    kind: ClassVar[str] = "order"


@pytest.mark.parametrize(
    ("event_class", "expected"),
    [
        (
            PricedOrder,
            {
                "/properties/warehouseId": "42",
                "/properties/orderUnit": '"ea"',
                "/properties/price": "123.456789012345678901",
                "/properties/orderId": '"e9be9fed-82a7-4b13-828c-7a5ad63526df"',
                "/properties/bookedOn": '"2026-03-14"',
            },
        ),
        (
            RoutedOrder,
            {
                "/properties/shippingAddress/properties/streetName": '"Unknown"',
                "/properties/orderLines/items/properties/unit": '"ea"',
            },
        ),
        pytest.param(
            RestrictedOrder,
            {
                "/properties/quantities": "[0,1,10,11,12,13,14,15,16,17,18,19,2,3,4,5,6,7,8,9]",
                "/properties/rules": '{"limits":[[{"retail":[0,1,10,11,12,13,14,15,16,17,18,19,2,3,4,5,6,7,8,9]}]]}',
            },
            id="unordered-defaults",
        ),
        pytest.param(
            OptionalOrder,
            {
                "/properties/tags": "[]",
                "/properties/options": "{}",
                "/properties/codes": "[]",
                "/properties/labels": "[]",
                "/properties/approvals": "[]",
            },
            id="python-only-defaults",
        ),
    ],
)
async def test_registering_event_types_sends_declared_defaults_separately_for_each_generation(
    monkeypatch: pytest.MonkeyPatch, event_class: type, expected: dict[str, str]
) -> None:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    register = AsyncMock(return_value=SimpleNamespace(IsAuthorized=True, ExceptionMessages=[], ValidationResults=[]))
    monkeypatch.setattr(connection, "stub", lambda _: SimpleNamespace(RegisterEventTypes=register))
    store = EventStore(connection, "orders")

    await store.event_types.register(event_class, OriginalOrder)

    (event,) = register.await_args.args[0].Types
    original, current = event.Generations
    assert (original.Generation, original.Schema, dict(original.PropertyDefaults)) == (
        1,
        '{"type":"object","title":"OriginalOrder","properties":{"currency":{"type":"string"}}}',
        {"/properties/currency": '"USD"'},
    )
    assert (current.Generation, current.Schema, dict(current.PropertyDefaults)) == (
        2,
        json_schema_text(event_class),
        expected,
    )
    assert event.Schema == current.Schema
    assert '"default":' not in current.Schema
    if event_class is OptionalOrder:
        assert '"note":{"type":["string","null"]}' in current.Schema


@pytest.mark.parametrize("collection", [set, frozenset])
def test_event_content_keeps_set_iteration_order(collection: type) -> None:
    quantities = collection(range(20))

    assert serialize(quantities) == list(quantities)
    assert to_json(quantities) == json.dumps(list(quantities), separators=(",", ":"))
