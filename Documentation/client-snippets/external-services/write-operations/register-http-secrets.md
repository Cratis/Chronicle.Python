```python
from cratis_chronicle import EventStore


async def register(
    event_store: EventStore, api_key: str, client_secret: str, customer_id: str, customer_token: str
) -> None:
    # Store the secrets first: registering a service that names a secret that is not stored is refused.
    await event_store.secrets.set("orders-api-key", api_key)
    await event_store.secrets.set("orders-client-secret", client_secret)
    await event_store.secrets.set(f"customer-{customer_id}-token", customer_token)

    await event_store.external_services.register(
        "OrdersApi",
        lambda builder: (
            builder.http("https://orders.example.com")
            .allow_writes()
            .http_put_upsert(
                "PutOrder",
                "/orders/{key}",
                lambda operation: (
                    # The header value comes from the stored secret when the request is built.
                    operation.with_secret_header("X-Api-Key", "orders-api-key")
                    # {key} is the key of the instance, so every order is written with its own customer's token.
                    .with_secret_header("X-Customer-Token", "customer-{key}-token")
                    # A body property takes its value from a secret the same way.
                    .with_secret_value("client_secret", "orders-client-secret")
                ),
            )
            .http_delete_remove(
                "DeleteOrder",
                "/orders/{key}",
                lambda operation: operation.without_body().with_secret_header("X-Api-Key", "orders-api-key"),
            )
        ),
    )
```
