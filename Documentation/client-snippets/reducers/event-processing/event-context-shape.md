```python
from cratis_chronicle import EventContext


# Illustrative subset of what cratis_chronicle.EventContext carries
def describe(context: EventContext) -> None:
    context.sequence_number  # int
    context.event_source_id  # str
    context.event_type  # EventType: id and delivered generation
    context.appended_generation  # int | None: original generation, if known
    context.occurred  # datetime | None
    context.correlation_id  # uuid.UUID | None
    context.causation  # tuple[Causation, ...]
    context.caused_by  # Identity | None
    # ... and more: see EventContext for the full member list
```
