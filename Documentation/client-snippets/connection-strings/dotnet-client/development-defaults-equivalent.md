```python
from cratis_chronicle import ChronicleClient, parse_connection_string

from_options = ChronicleClient(
    parse_connection_string("chronicle://chronicle-dev-client:chronicle-dev-secret@localhost:35000")
)

from_connection_string = ChronicleClient("chronicle://localhost:35000")
```
