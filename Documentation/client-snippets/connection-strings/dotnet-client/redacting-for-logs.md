```python
import logging

from cratis_chronicle import parse_connection_string

logger = logging.getLogger(__name__)

options = parse_connection_string("chronicle://clientId:clientSecret@server.example.com:35000")

# str() and repr() of the options never contain the client secret.
# Logs: Connecting to chronicle://clientId:****@server.example.com:35000
logger.info("Connecting to %s", options)
```
