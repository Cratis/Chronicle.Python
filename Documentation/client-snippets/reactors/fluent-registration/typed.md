```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class InvoiceIssued:
    customer: str
    amount: Decimal


@event_type
@dataclass
class InvoicePaid:
    amount: Decimal


class InvoiceNotifications(Protocol):
    async def issued(self, customer: str, amount: Decimal) -> None: ...
    async def paid(self, invoice_id: str, amount: Decimal) -> None: ...


@reactor(id="invoice-notifications")
class InvoiceNotificationsReactor:
    def __init__(self, notifications: InvoiceNotifications) -> None:
        self._notifications = notifications

    async def issued(self, event: InvoiceIssued) -> None:
        await self._notifications.issued(event.customer, event.amount)

    async def paid(self, event: InvoicePaid, context: EventContext) -> None:
        await self._notifications.paid(context.event_source_id, event.amount)


async def register(store: EventStore, notifications: InvoiceNotifications) -> None:
    await store.event_types.register(InvoiceIssued, InvoicePaid)
    await store.reactors.register(InvoiceNotificationsReactor(notifications))
```
