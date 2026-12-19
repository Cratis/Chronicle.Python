```python
from dataclasses import dataclass

from cratis_chronicle import ChronicleClient
from cratis_chronicle.serialization import to_json


@dataclass
class CamelCasingProfile:
    first_name: str


# The Python client uses camelCase for serialized fields without a naming policy argument.
client = ChronicleClient("chronicle://localhost:35000")
print(to_json(CamelCasingProfile("Ada")))  # {"firstName":"Ada"}
```
