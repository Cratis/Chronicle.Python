```python
from cratis_chronicle import ChronicleClient, ChronicleConnectionOptions


def create_client(host: str, port: int, client_id: str, client_secret: str) -> ChronicleClient:
    options = ChronicleConnectionOptions(
        host=host,
        port=port,
        client_id=client_id,
        client_secret=client_secret,
        skip_tls_validation=False,
    )
    return ChronicleClient(options)
```
