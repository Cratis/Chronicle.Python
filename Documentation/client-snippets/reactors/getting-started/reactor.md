```python
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from cratis_chronicle import EventContext, reactor


class EmailGateway(Protocol):
    async def send_order_placed(self, email: str, amount: Decimal, occurred: datetime | None) -> None: ...


# Chronicle finds the handler by the event type annotated on its first parameter, not by its name.
@reactor
class OrderNotificationsReactor:
    def __init__(self, email_gateway: EmailGateway) -> None:
        self._email_gateway = email_gateway

    async def placed(self, event: OrderPlaced, context: EventContext) -> None:
        await self._email_gateway.send_order_placed(event.customer_email, event.total_amount, context.occurred)
```
