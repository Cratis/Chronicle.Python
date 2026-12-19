```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from cratis_chronicle import EventContext, EventStore, event_type, from_event, reactor


@event_type
@dataclass
class EventProcessingOrderPlaced:
    total: Decimal


@from_event(EventProcessingOrderPlaced)
@dataclass
class EventProcessingOrder:
    total: Decimal = Decimal("0")


class ShippingService(Protocol):
    async def schedule(self, order: EventProcessingOrder, price: Decimal) -> None: ...


class PricingService(Protocol):
    def price_for(self, order: EventProcessingOrder) -> Decimal: ...


@reactor
class OrderProcessor:
    # Pass services to the constructor and look up the read model in the handler.
    def __init__(self, store: EventStore, shipping: ShippingService, pricing: PricingService) -> None:
        self._store = store
        self._shipping = shipping
        self._pricing = pricing

    async def order_placed(self, event: EventProcessingOrderPlaced, context: EventContext) -> None:
        order = await self._store.read_models.get_instance_by_key(EventProcessingOrder, context.event_source_id)
        if order is None:
            raise LookupError(f"Order {context.event_source_id} is not available")
        await self._shipping.schedule(order, self._pricing.price_for(order))
```
