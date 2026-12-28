```python
from cratis_chronicle import EventStore


async def register(event_store: EventStore, token: str) -> None:
    await event_store.external_services.register(
        "CustomersApi",
        lambda builder: (
            builder.http("https://api.example.com")
            .with_bearer_token(token)
            .allow_writes()
            .http_upsert("PutCustomer", "PUT", "/customers/{key}")
            .http_remove("DeleteCustomer", "DELETE", "/customers/{key}")
            .http_read("GetCustomer", "GET", "/customers/{key}", lambda operation: operation.without_body())
        ),
    )
```
