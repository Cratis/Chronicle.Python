```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor
from cratis_chronicle.events import EventObservationState


@event_type
@dataclass
class OnceOnlyOrderPlaced:
    order_id: str


@reactor
class OnceOnlyOrderReactor:
    def send_notification(self, event: OnceOnlyOrderPlaced, context: EventContext) -> None:
        # The replay guard does not suppress ordinary retries.
        if context.observation_state == EventObservationState.REPLAY:
            return
        self._notify(event.order_id)

    def _notify(self, order_id: str) -> None: ...
```
