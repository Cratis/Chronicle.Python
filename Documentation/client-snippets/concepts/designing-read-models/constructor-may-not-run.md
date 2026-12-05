```python
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class LineItem:
    product_name: str
    quantity: int
    price: Decimal


# Don't rely on this. A reader that does not construct the dataclass never runs it.
@dataclass
class OrderSummary:
    id: OrderId
    lines: list[LineItem] | None = None

    def __post_init__(self) -> None:
        if self.lines is None:
            self.lines = []
```
