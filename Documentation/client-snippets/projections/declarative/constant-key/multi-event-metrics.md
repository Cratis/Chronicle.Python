```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecConstantKeyPageViewed:
    page_url: str


@event_type
@dataclass
class DecConstantKeyButtonClicked:
    button_id: str


@event_type
@dataclass
class DecConstantKeyFormSubmitted:
    form_id: str


@dataclass
class DecConstantKeyEngagementMetrics:
    page_views: int = 0
    button_clicks: int = 0
    form_submissions: int = 0


@projection(DecConstantKeyEngagementMetrics)
class DecConstantKeyEngagementMetricsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        metrics_key = "$value(metrics)"
        builder.from_(DecConstantKeyPageViewed, key=metrics_key).count("page_views")
        builder.from_(DecConstantKeyButtonClicked, key=metrics_key).count("button_clicks")
        builder.from_(DecConstantKeyFormSubmitted, key=metrics_key).count("form_submissions")
```
