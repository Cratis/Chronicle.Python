```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from cratis_chronicle import EventStore, ScheduledAppendsNotSupportedError, ScheduleStatus, event_type


@event_type
@dataclass
class TrialEnded:
    ends_at: str


async def grant_trial(store: EventStore, vessel_id: str, days: int) -> None:
    ends_at = datetime.now(timezone.utc) + timedelta(days=days)

    try:
        # The key comes from the business meaning. Granting again replaces the pending schedule.
        result = await store.event_log.schedule_append(
            f"trial:{vessel_id}", ends_at, vessel_id, TrialEnded(ends_at.isoformat())
        )
    except ScheduledAppendsNotSupportedError:
        # The connected kernel is too old; nothing was sent.
        return

    if result.status is ScheduleStatus.REJECTED:
        print(", ".join(result.errors))
```
