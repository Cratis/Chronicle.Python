```python
from dataclasses import dataclass, field
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound


@event_type
@dataclass
class MbChildrenChildFromEventConfigurationAdded:
    dashboard_id: str
    configuration_id: str
    name: str


@event_type
@dataclass
class MbChildrenChildFromEventConfigurationRenamed:
    dashboard_id: str
    id: str
    name: str


@dataclass
class MbChildrenChildFromEventConfiguration:
    id: str = ""
    name: str = ""


@model_bound
@dataclass
class MbChildrenChildFromEventDashboard:
    id: str = ""
    name: str = ""
    # In Python both events are declared on the collection, not on the child type.
    configurations: Annotated[
        list[MbChildrenChildFromEventConfiguration],
        children_from(
            MbChildrenChildFromEventConfigurationAdded,
            key="configuration_id",
            parent_key="dashboard_id",
            identified_by="id",
        ),
        children_from(MbChildrenChildFromEventConfigurationRenamed, key="id", parent_key="dashboard_id"),
    ] = field(default_factory=list)
```
