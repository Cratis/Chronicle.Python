```python
from cratis_chronicle import EventStore


async def register(event_store: EventStore) -> None:
    await event_store.external_services.register(
        "Ledger",
        lambda builder: (
            builder.grpc("https://ledger.example.com")
            .allow_writes()
            .grpc_upsert("PutAccount", "ledger.Accounts/Put", "account_id", "account")
            .grpc_remove("CloseAccount", "ledger.Accounts/Close", "account_id")
            .grpc_read("GetAccount", "ledger.Accounts/Get", "account_id")
        ),
    )
```
