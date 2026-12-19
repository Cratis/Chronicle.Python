```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbConstantKeyOrderPlacedForMetrics:
    pass


@event_type
@dataclass
class MbConstantKeyUserLoggedIn:
    pass


@event_type
@dataclass
class MbConstantKeyUserLoggedOut:
    pass


@event_type
@dataclass
class MbConstantKeyErrorOccurred:
    pass


@dataclass
class MbConstantKeySystemMetrics:
    total_orders: int = 0
    active_sessions: int = 0
    total_errors: int = 0


# Python gives each fluent event mapping the same constant key.
@projection(MbConstantKeySystemMetrics)
class MbConstantKeySystemMetricsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        metrics_key = "$value(metrics)"
        builder.from_(MbConstantKeyOrderPlacedForMetrics, key=metrics_key).count("total_orders")
        builder.from_(MbConstantKeyUserLoggedIn, key=metrics_key).increment("active_sessions")
        builder.from_(MbConstantKeyUserLoggedOut, key=metrics_key).decrement("active_sessions")
        builder.from_(MbConstantKeyErrorOccurred, key=metrics_key).count("total_errors")
```
