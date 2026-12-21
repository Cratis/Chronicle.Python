```python
from dataclasses import dataclass

from cratis_chronicle import event_type, reducer


@event_type
@dataclass
class ValueRecorded:
    value: int


@dataclass
class SwitchableReadModel:
    value: int


# Disable background observation without switching to on-demand reads.
@reducer(SwitchableReadModel, active=False)
class SwitchableReducer:
    def recorded(self, event: ValueRecorded, current: SwitchableReadModel | None) -> SwitchableReadModel:
        return SwitchableReadModel(event.value)
```
