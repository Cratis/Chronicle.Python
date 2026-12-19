```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, EventStore, event_type, reducer


@event_type
@dataclass
class MetricSampled:
    value: int


@dataclass
class ExperimentalMetrics:
    sample_count: int


async def register_metrics(store: EventStore, *, development: bool) -> None:
    # Pass the application's development setting at startup.
    @reducer(ExperimentalMetrics, active=not development)
    class ExperimentalMetricsReducer:
        def sampled(self, event: MetricSampled, current: ExperimentalMetrics | None) -> ExperimentalMetrics:
            return ExperimentalMetrics((current.sample_count if current else 0) + 1)

    await store.register(Artifacts.of([MetricSampled, ExperimentalMetricsReducer]))
```
