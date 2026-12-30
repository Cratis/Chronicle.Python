```python
from cratis_chronicle import EventStore, SecretScope


async def manage(event_store: EventStore, api_key: str, tenant_api_key: str, token: str) -> None:
    # A secret of the event store: every namespace of it sees the secret.
    await event_store.secrets.set("orders-api-key", api_key)

    # A secret of one namespace, the namespace of the event store the client uses, takes precedence over one of the event store.
    await event_store.secrets.set("orders-api-key", tenant_api_key, SecretScope.NAMESPACE)

    # A global secret is visible to every event store, so only an administrator can set it.
    await event_store.secrets.set("shared-webhook-token", token, SecretScope.GLOBAL)

    # Only names and scopes come back; there is no way to read a value.
    for secret in await event_store.secrets.list():
        print(f"{secret.name} ({secret.scope.value})")

    removed = await event_store.secrets.remove("orders-api-key", SecretScope.NAMESPACE)
```
