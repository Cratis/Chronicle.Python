```python
from cratis_chronicle import Artifacts, ChronicleClient

# Register exactly these artifacts instead of discovering every decorated class.
artifacts = Artifacts.of([StockReceived, StockPicked, WarehouseStockProjection])

async with ChronicleClient("chronicle://localhost:35000", artifacts=artifacts) as client:
    store = await client.get_event_store("warehouse")
```
