```python
from os import environ
from pathlib import Path

from cratis_chronicle import ChronicleClient

# Python configures server trust with PEM roots instead of a PFX certificate pin.
client = ChronicleClient(
    environ["CHRONICLE_CONNECTION_STRING"],
    root_certificates=Path("/certs/chronicle-ca.pem").read_bytes(),
)
```
