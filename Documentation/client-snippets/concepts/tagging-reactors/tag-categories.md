```python
from cratis_chronicle import reactor, tag


@tag("Notifications", "ExternalAPI", "MessageQueue", "FileSystem")  # By integration type
@tag("Sales", "Inventory", "Customer", "Shipping")  # By domain
@tag("Email", "SMS", "Push", "Webhook")  # By communication channel
@tag("Integration", "Alerting", "Monitoring", "Automation")  # By purpose
@tag("Customer", "Operations", "Finance", "Support")  # By stakeholder
@reactor
class TaggingReactorsCategoryExamplesReactor:
    pass
```
