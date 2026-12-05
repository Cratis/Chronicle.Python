```python
# Events forwarded from "source-event-store" arrive in the sequence "inbox-source-event-store".
inbox = store.get_event_sequence("inbox-source-event-store")
forwarded = await inbox.get_from()
```
