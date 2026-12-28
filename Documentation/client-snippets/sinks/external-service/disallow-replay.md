```python
from dataclasses import dataclass

from cratis_chronicle import ExternalServiceReplay, external_service_sink, read_model


@external_service_sink(
    "CustomersApi",
    upsert="PutCustomer",
    read="GetCustomer",
    replay=ExternalServiceReplay.DISALLOWED,
)
@read_model
@dataclass
class Customer:
    name: str = ""
```
