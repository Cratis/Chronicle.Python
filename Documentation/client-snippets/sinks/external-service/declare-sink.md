```python
from dataclasses import dataclass

from cratis_chronicle import external_service_sink, read_model


@external_service_sink("CustomersApi", upsert="PutCustomer", remove="DeleteCustomer", read="GetCustomer")
@read_model
@dataclass
class Customer:
    name: str = ""
```
