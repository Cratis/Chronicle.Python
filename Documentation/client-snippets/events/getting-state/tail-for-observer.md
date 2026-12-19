```python
from cratis_chronicle import EventSequence
from cratis_chronicle.observation import discover_handlers


async def get_relevant_tail(sequence: EventSequence, reactor_type: type) -> int:
    event_types = [handler.event_class for handler in discover_handlers(reactor_type).values()]
    return await sequence.get_tail_sequence_number(event_types=event_types)
```
