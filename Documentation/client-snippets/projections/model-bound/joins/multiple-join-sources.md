```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, join, model_bound


@event_type
@dataclass
class MbJoinsSourcesLineItemAdded:
    product_id: str


@event_type
@dataclass
class MbJoinsSourcesProductCatalogUpdated:
    name: str
    description: str


@event_type
@dataclass
class MbJoinsSourcesPricingUpdated:
    current_price: Decimal


# Keyed by product id, so both joins below go through the child's own key.
@dataclass
class MbJoinsSourcesOrderLine:
    product_id: str = ""
    product_name: Annotated[str, join(MbJoinsSourcesProductCatalogUpdated, on="product_id", property="name")] = ""
    description: Annotated[str, join(MbJoinsSourcesProductCatalogUpdated, on="product_id", property="description")] = ""
    unit_price: Annotated[Decimal, join(MbJoinsSourcesPricingUpdated, on="product_id", property="current_price")] = (
        Decimal(0)
    )


@model_bound
@dataclass
class MbJoinsSourcesOrder:
    order_id: str = ""
    lines: Annotated[
        list[MbJoinsSourcesOrderLine],
        children_from(MbJoinsSourcesLineItemAdded, key="product_id"),
    ] = field(default_factory=list)
```
