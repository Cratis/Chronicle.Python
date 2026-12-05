```python
from dataclasses import dataclass

from cratis_chronicle import event_type, reactor


@event_type
@dataclass
class WelcomeEmailRequested:
    email: str


@reactor(start_at_tail=True)
class SendWelcomeEmails:
    async def requested(self, event: WelcomeEmailRequested) -> None:
        # Runs for events appended after this reactor was first registered.
        # It does not run for the history that was already in the event log.
        ...
```
