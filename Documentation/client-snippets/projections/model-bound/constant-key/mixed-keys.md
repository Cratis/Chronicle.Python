```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbConstantKeyUserRegistered:
    name: str


@event_type
@dataclass
class MbConstantKeyOrderPlacedGlobal:
    pass


@dataclass
class MbConstantKeyUserDashboard:
    user_id: str = ""
    name: str = ""
    platform_total_orders: int = 0


# Python leaves the user mapping on the default key and sets the global key in the fluent mapping.
@projection(MbConstantKeyUserDashboard)
class MbConstantKeyUserDashboardProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbConstantKeyUserRegistered).set_from_event_source_id("user_id").set("name")
        builder.from_(MbConstantKeyOrderPlacedGlobal, key="$value(global-stats)").count("platform_total_orders")
```
