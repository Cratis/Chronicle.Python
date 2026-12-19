```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, from_event, tag


@event_type
@dataclass
class TaggingProductRegistered:
    product_id: str
    name: str
    quantity_in_stock: int
    unit_price: Decimal


@tag("Inventory", "Operations")
@from_event(TaggingProductRegistered, key="product_id")
@dataclass
class TaggingProductInventory:
    product_id: str = ""
    name: str = ""
    quantity_in_stock: int = 0
    unit_price: Decimal = Decimal(0)
```
