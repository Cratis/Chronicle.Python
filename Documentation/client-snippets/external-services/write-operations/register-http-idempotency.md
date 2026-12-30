```python
from cratis_chronicle import EventStore


async def register(event_store: EventStore) -> None:
    await event_store.external_services.register(
        "OrdersApi",
        lambda builder: (
            builder.http("https://orders.example.com")
            .allow_writes()
            # A POST is not idempotent by its verb; the service honors the Idempotency-Key header, so say so.
            .http_post_upsert("CreateOrder", "/orders/{key}", lambda operation: operation.idempotent())
            # A DELETE is idempotent by its verb; this service appends to an audit trail, so it is not.
            .http_delete_remove("CancelOrder", "/orders/{key}", lambda operation: operation.not_idempotent())
            .http_get_read("GetOrder", "/orders/{key}")
        ),
    )
```
