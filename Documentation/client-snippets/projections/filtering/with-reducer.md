```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, reducer


@dataclass
class FilteringPremiumOrderTotals:
    count: int = 0
    total: Decimal = Decimal(0)


@reducer(FilteringPremiumOrderTotals)
class FilteringPremiumOrderTotalsReducer:
    def placed(
        self,
        event: FilteringWithReactorOrderPlaced,
        current: FilteringPremiumOrderTotals | None,
        context: EventContext,
    ) -> FilteringPremiumOrderTotals | None:
        # Python checks the tag after delivery and leaves untagged events out of the totals.
        if "premium" not in context.tags:
            return current

        totals = current or FilteringPremiumOrderTotals()
        return FilteringPremiumOrderTotals(totals.count + 1, totals.total + event.total_amount)
```
