```python
from cratis_chronicle import EventStore, ScheduledAppendState


async def report(store: EventStore, vessel_id: str) -> None:
    one = await store.event_log.get_scheduled_append(f"trial:{vessel_id}")
    if one is not None and one.state is ScheduledAppendState.FAILED:
        print(f"{one.key} failed after {one.attempts} attempts: {one.last_error}")

    pending = await store.event_log.get_scheduled_appends(event_source_id=vessel_id, state=ScheduledAppendState.PENDING)
    for schedule in pending:
        print(f"{schedule.key} is due {schedule.due}")
```
