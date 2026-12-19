```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class DecVariantIssueCreated:
    title: str


@event_type
@dataclass
class DecVariantPullRequestCreated:
    pull_request_url: str
```
