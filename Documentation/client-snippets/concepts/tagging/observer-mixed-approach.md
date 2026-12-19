```python
from cratis_chronicle import reactor, tag


@tag("Notifications", "SMS")
@tag("Customer")
@reactor
class TaggingSmsNotificationReactor:
    pass


# Or mix single and multiple labels the other way around
@tag("Integration")
@tag("ExternalAPI", "Inventory")
@reactor
class TaggingInventorySyncReactorMixed:
    pass
```
