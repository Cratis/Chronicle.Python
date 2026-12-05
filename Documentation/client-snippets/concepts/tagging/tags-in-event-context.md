```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, reducer


@dataclass
class TaggingUserAnalytics:
    login_count: int = 0
    critical_login_count: int = 0


@reducer(TaggingUserAnalytics)
class TaggingUserAnalyticsReducer:
    def logged_in(
        self, event: TaggingUserLoggedIn, current: TaggingUserAnalytics | None, context: EventContext
    ) -> TaggingUserAnalytics:
        analytics = current or TaggingUserAnalytics()
        # Access tags from the event context
        is_critical = "critical" in context.tags
        return TaggingUserAnalytics(
            login_count=analytics.login_count + 1,
            critical_login_count=analytics.critical_login_count + (1 if is_critical else 0),
        )
```
