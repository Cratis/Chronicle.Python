```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass(frozen=True)
class VibeCancelled:
    pass


@dataclass(frozen=True)
class VibeAttendees:
    host: str


@dataclass(frozen=True)
class CreateNotification:
    host: str


# A Python reactor must load the read model and send the request explicitly.
def notification_for_cancellation(_event: VibeCancelled, attendees: VibeAttendees) -> CreateNotification:
    return CreateNotification(attendees.host)


def test_cancelling_a_vibe_requests_a_notification_for_the_host() -> None:
    request = notification_for_cancellation(VibeCancelled(), VibeAttendees(host="Ada"))

    assert request == CreateNotification(host="Ada")
```
