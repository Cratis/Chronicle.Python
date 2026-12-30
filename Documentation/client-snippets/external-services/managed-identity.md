```python
from cratis_chronicle import EventStore


async def register(event_store: EventStore) -> None:
    # The kernel acquires the token with its own identity, for the scope the operator approved.
    await event_store.external_services.register(
        "OrdersApi",
        lambda builder: builder.http("https://orders.example.com").with_managed_identity(
            "api://<orders-application-id>/.default"
        ),
    )

    # A user-assigned identity names its client id.
    await event_store.external_services.register(
        "BillingApi",
        lambda builder: builder.http("https://billing.example.com").with_managed_identity(
            "api://<billing-application-id>/.default", "<managed-identity-client-id>"
        ),
    )
```
