```python
# This uses the source type "Account" and the default stream.
result = await event_log.append(account_id, AccountOpened(owner), event_source=AccountEventSource)
result.raise_if_failed()
```
