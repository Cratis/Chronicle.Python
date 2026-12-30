```python
from cratis_chronicle import EventStore


async def register(event_store: EventStore, token: str) -> None:
    await event_store.external_services.register(
        "CustomersApi",
        lambda builder: (
            builder.http("https://api.example.com")
            .with_bearer_token(token)
            .allow_writes()
            .http_put_upsert("PutCustomer", "/customers/{key}")
            .http_delete_remove("DeleteCustomer", "/customers/{key}")
            .http_get_read("GetCustomer", "/customers/{key}", lambda operation: operation.without_body())
        ),
    )
```
