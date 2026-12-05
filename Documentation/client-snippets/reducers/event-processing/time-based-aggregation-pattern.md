```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class MetricRecorded:
    value: Decimal


@dataclass
class HourlyMetrics:
    # JSON object keys are strings, so the hour is stored as one
    metrics_by_hour: dict[str, Decimal]


@reducer(HourlyMetrics)
class HourlyMetricsReducer:
    def recorded(
        self,
        event: MetricRecorded,
        current: HourlyMetrics | None,
        context: EventContext,
    ) -> HourlyMetrics:
        metrics_by_hour = dict(current.metrics_by_hour if current else {})
        hour = str(context.occurred.hour) if context.occurred else "0"
        metrics_by_hour[hour] = metrics_by_hour.get(hour, Decimal(0)) + event.value
        return HourlyMetrics(metrics_by_hour)
```
