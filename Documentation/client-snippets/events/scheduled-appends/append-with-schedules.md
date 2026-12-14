```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from cratis_chronicle import EventStore, ScheduledAppendsNotSupportedError, ScheduledEvent, event_type


@event_type
@dataclass
class TrialGrantedWithEnd:
    days: int


@event_type
@dataclass
class TrialExpiredWithEnd:
    ends_at: str


async def grant_trial_with_end(store: EventStore, vessel_id: str, days: int) -> bool:
    ends_at = datetime.now(timezone.utc) + timedelta(days=days)

    try:
        # Both are committed together: nothing is appended or scheduled unless this succeeds.
        result = await store.event_log.append_many_with_schedules(
            vessel_id,
            [TrialGrantedWithEnd(days)],
            # The key comes from the business meaning. Granting again replaces the pending end.
            [ScheduledEvent(f"trial:{vessel_id}", ends_at, vessel_id, TrialExpiredWithEnd(ends_at.isoformat()))],
        )
    except ScheduledAppendsNotSupportedError:
        # The connected kernel is too old; nothing was sent.
        return False

    return result.is_success
```
