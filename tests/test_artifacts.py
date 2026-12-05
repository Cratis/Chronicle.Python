# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from dataclasses import dataclass

import pytest
from cratis_chronicle_contracts import events_constraints_pb2, projections_pb2

from cratis_chronicle import (
    ConstraintBuilder,
    EventContext,
    InvalidArtifactError,
    ProjectionBuilder,
    UnknownEventTypeError,
    event_type,
    projection,
    reactor,
    reducer,
)
from cratis_chronicle.events import EventType, event_type_of
from cratis_chronicle.observation import discover_handlers
from cratis_chronicle.projections import build_definition


@event_type
@dataclass
class OrderPlaced:
    customer_name: str
    total: float


@event_type(id="order-shipped", generation=2)
@dataclass
class OrderShipped:
    carrier: str


@dataclass
class Order:
    customer_name: str = ""
    total: float = 0
    shipments: int = 0


def test_an_event_type_defaults_to_the_class_name_and_generation_one() -> None:
    assert event_type_of(OrderPlaced) == EventType("OrderPlaced", 1)
    assert event_type_of(OrderShipped("dhl")) == EventType("order-shipped", 2)


def test_an_undecorated_class_is_not_an_event() -> None:
    with pytest.raises(UnknownEventTypeError):
        event_type_of(Order)


def test_handlers_are_found_by_the_event_type_of_their_first_parameter() -> None:
    @reactor
    class Shipping:
        async def placed(self, event: OrderPlaced, context: EventContext) -> None: ...

        def shipped(self, event: OrderShipped) -> None: ...

        def helper(self, value: int) -> None: ...

    handlers = discover_handlers(Shipping)

    assert {event_type_id: handler.name for event_type_id, handler in handlers.items()} == {
        "OrderPlaced": "placed",
        "order-shipped": "shipped",
    }
    assert handlers["OrderPlaced"].parameters == ("context",) and handlers["OrderPlaced"].is_async


def test_a_reducer_method_taking_something_unknown_is_refused() -> None:
    with pytest.raises(InvalidArtifactError):

        @reducer(Order)
        class Orders:
            def placed(self, event: OrderPlaced, current: Order | None, extra: int) -> Order: ...


def test_a_projection_becomes_the_definition_the_kernel_expects() -> None:
    @projection(Order, id="orders")
    class Orders:
        def define(self, builder: ProjectionBuilder) -> None:
            builder.from_(OrderPlaced).set("customer_name").set("total", from_context="sequence_number")
            builder.from_(OrderShipped, key="carrier").increment("shipments")
            builder.removed_with(OrderShipped)

    definition = build_definition(Orders())

    assert (definition.Identifier, definition.ReadModel, definition.IsActive) == ("orders", "Order", True)
    assert definition.InitialModelState == '{"customerName":"","total":0,"shipments":0}'
    placed, shipped = definition.From
    assert placed.Key.Id == "OrderPlaced" and placed.Value.Key == "$eventSourceId"
    assert dict(placed.Value.Properties) == {"customerName": "customerName", "total": "$eventContext(sequenceNumber)"}
    assert (shipped.Key.Id, shipped.Key.Generation, shipped.Value.Key) == ("order-shipped", 2, "carrier")
    assert dict(shipped.Value.Properties) == {"shipments": "$increment"}
    assert definition.RemovedWith[0].Value.Key == "$eventSourceId"
    assert definition.AutoMap == projections_pb2.Enabled


def test_a_unique_constraint_becomes_the_definition_the_kernel_expects() -> None:
    builder = ConstraintBuilder()
    builder.unique("unique-customer").on(OrderPlaced, "customer_name").removed_with(OrderShipped).ignore_casing()

    (constraint,) = builder._contracts()

    assert constraint.Type == events_constraints_pb2.Unique
    assert list(constraint.RemovedWith) == ["order-shipped"]
    definition = constraint.Definition.Value0
    assert definition.IgnoreCasing
    assert [(d.EventTypeId, list(d.Properties)) for d in definition.EventDefinitions] == [
        ("OrderPlaced", ["customerName"])
    ]
