```python
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, EventStore, from_event, reactor


@from_event(FilteringWithReactorOrderPlaced)
@dataclass
class FilteringWithReactorOrderSummary:
    customer_id: str = ""
    total_amount: Decimal = Decimal(0)


@reactor
class FilteringWithReactorPremiumOrderNotifier:
    def __init__(self, notify: Callable[[FilteringWithReactorOrderPlaced], Awaitable[None]]) -> None:
        self._notify = notify

    async def placed(self, event: FilteringWithReactorOrderPlaced, context: EventContext) -> None:
        # Python checks the tag after delivery, before performing the side effect.
        if "premium" in context.tags:
            await self._notify(event)


async def register_order_consumers(
    store: EventStore, notify: Callable[[FilteringWithReactorOrderPlaced], Awaitable[None]]
) -> None:
    await store.event_types.register(FilteringWithReactorOrderPlaced)
    await store.projections.register(FilteringWithReactorOrderSummary)
    await store.reactors.register(FilteringWithReactorPremiumOrderNotifier(notify))
```
