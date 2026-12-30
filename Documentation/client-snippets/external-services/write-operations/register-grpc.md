```python
from cratis_chronicle import EventStore, ExternalServiceIdempotency


async def register(event_store: EventStore) -> None:
    await event_store.external_services.register(
        "Ledger",
        lambda builder: (
            builder.grpc("https://ledger.example.com")
            .allow_writes()
            # A gRPC method has no verb to imply it, so every write states whether repeating it is safe.
            .grpc_upsert(
                "PutAccount",
                "ledger.Accounts/Put",
                "account_id",
                "account",
                idempotency=ExternalServiceIdempotency.IDEMPOTENT,
            )
            .grpc_remove(
                "CloseAccount",
                "ledger.Accounts/Close",
                "account_id",
                idempotency=ExternalServiceIdempotency.NOT_IDEMPOTENT,
            )
            .grpc_read("GetAccount", "ledger.Accounts/Get", "account_id")
        ),
    )
```
