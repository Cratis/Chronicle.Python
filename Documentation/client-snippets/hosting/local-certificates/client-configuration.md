```python
from pathlib import Path

from cratis_chronicle import ChronicleClient, ChronicleConnectionOptions


def create_local_client(certificate: Path, client_id: str, client_secret: str) -> ChronicleClient:
    options = ChronicleConnectionOptions(
        host="localhost", client_id=client_id, client_secret=client_secret, skip_tls_validation=False
    )
    # Use the public development certificate in PEM format, not the PFX containing the private key.
    return ChronicleClient(options, root_certificates=certificate.read_bytes())
```
