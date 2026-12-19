```python
from cratis_chronicle import EventContext, reactor


@reactor
class CatalogImportAudit:
    def imported(self, event: CatalogItemImported, context: EventContext) -> None:
        # Name matching is case-sensitive. One name can have several values.
        batch_ids = [tag.value for tag in context.named_tags if tag.name == "import-batch"]
        print(f"{event.sku} imported in batch(es) {', '.join(batch_ids)}")
```
