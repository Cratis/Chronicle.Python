```python
# Uses AccountEventSource and the events declared above. Both go to the same stream.
batch = await event_log.append_many(
    account_id,
    [MoneyDeposited(deposit), MoneyWithdrawn(withdrawal)],
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id=month,
)
batch.raise_if_failed()
```
