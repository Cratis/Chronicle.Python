```python
from cratis_chronicle import reactor, tag


# One decorator takes any number of labels; Python needs no plural form
@tag("Notifications", "Customer", "Email")
@reactor
class TaggingCustomerNotificationReactor:
    pass
```
