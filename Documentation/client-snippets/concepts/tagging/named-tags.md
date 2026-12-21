```python
from dataclasses import dataclass

from cratis_chronicle import AppendResult, EventSequence, NamedTag, event_type, tag


@event_type
@tag("catalog")
@dataclass
class CatalogItemImported:
    sku: str
    title: str


async def import_item(event_log: EventSequence, item_id: str, sku: str, title: str, batch_id: str) -> AppendResult:
    return await event_log.append(
        item_id,
        CatalogItemImported(sku, title),
        tags=["import"],
        named_tags=[NamedTag("import-batch", batch_id), NamedTag("source-system", "erp")],
    )
```
