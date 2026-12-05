```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class CrudComparisonCustomerRegistered:
    name: str
    address: str


@event_type
@dataclass
class CrudComparisonAddressChanged:
    address: str
```
