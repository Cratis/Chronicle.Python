```python
from pathlib import Path

from cratis_chronicle import ChronicleClient

client = ChronicleClient(
    "chronicle://my-server:35000?skipTlsValidation=false",
    root_certificates=Path("/certs/ca.pem").read_bytes(),
)
```
