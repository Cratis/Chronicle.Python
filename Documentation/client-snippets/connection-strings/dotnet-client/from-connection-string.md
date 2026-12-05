```python
from cratis_chronicle import ChronicleClient, ChronicleConnectionOptions

options = ChronicleConnectionOptions.parse("chronicle://localhost:35000")

# Other client options are keyword arguments of the client.
client = ChronicleClient(options, connect_timeout=10.0)
```
