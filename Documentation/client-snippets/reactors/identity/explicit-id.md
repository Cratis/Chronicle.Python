```python
from cratis_chronicle import reactor


# For an already deployed reactor, use its existing stored observer id here.
@reactor(id="MyApp.Orders.SendWelcomeEmail")
class SendWelcomeEmail:
    # Keep the existing event handlers unchanged.
    async def customer_registered(self, event: CustomerRegistered) -> None: ...
```
