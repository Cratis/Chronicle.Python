```python
from collections.abc import Sequence
from dataclasses import dataclass

from cratis_chronicle import AppendOutcome, EventSequence, event_type


@event_type
@dataclass
class ImportedItemAdded:
    sku: str
    quantity: int


async def import_items(
    log: EventSequence, cart_id: str, items: Sequence[ImportedItemAdded], import_id: str
) -> bool:
    # Python takes a key per event. Keep the same item order and import ID on retry.
    keyed_items = [(item, f"import:{import_id}:{index}") for index, item in enumerate(items)]
    result = await log.append_many_once(cart_id, keyed_items)

    # Outcomes are in input order. Report whether this call wrote every item for the first time.
    return result.is_success and all(outcome == AppendOutcome.COMMITTED for outcome in result.outcomes)
```
