```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ProductListedWithNestedPromotion:
    name: str
    base_price: Decimal


@event_type
@dataclass
class PromotionAppliedWithNestedPromotion:
    label: str
    discount_percent: int
    valid_until: datetime


@event_type
@dataclass
class PromotionRemovedWithNestedPromotion:
    pass


@dataclass
class PromotionForNestedProduct:
    label: str
    discount_percent: int
    valid_until: datetime


@dataclass
class ProductWithNestedPromotion:
    name: str = ""
    base_price: Decimal = Decimal(0)
    promotion: PromotionForNestedProduct | None = None


@projection(ProductWithNestedPromotion)
class ProductProjectionWithNestedPromotion:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ProductListedWithNestedPromotion)

        # Python maps promotion fields with dotted paths and clears the promotion with None.
        (
            builder.from_(PromotionAppliedWithNestedPromotion)
            .set("promotion.label", from_="label")
            .set("promotion.discount_percent", from_="discount_percent")
            .set("promotion.valid_until", from_="valid_until")
        )
        builder.from_(PromotionRemovedWithNestedPromotion).set_value("promotion", None)
```
