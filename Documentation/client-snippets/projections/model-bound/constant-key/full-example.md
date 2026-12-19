```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbConstantKeyProductPurchased:
    product_id: str
    amount: Decimal


@event_type
@dataclass
class MbConstantKeyProductReturned:
    product_id: str
    amount: Decimal


@event_type
@dataclass
class MbConstantKeyPageViewed:
    page_url: str


@dataclass
class MbConstantKeyStoreMetrics:
    total_purchases: int = 0
    total_returns: int = 0
    net_transactions: int = 0
    total_page_views: int = 0


# Python gives each fluent event mapping the same constant key.
@projection(MbConstantKeyStoreMetrics)
class MbConstantKeyStoreMetricsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        store_key = "$value(store)"
        builder.from_(MbConstantKeyProductPurchased, key=store_key).count("total_purchases").increment(
            "net_transactions"
        )
        builder.from_(MbConstantKeyProductReturned, key=store_key).count("total_returns").decrement(
            "net_transactions"
        )
        builder.from_(MbConstantKeyPageViewed, key=store_key).count("total_page_views")
```
