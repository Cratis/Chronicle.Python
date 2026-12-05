```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecSetPropsAccount)
class DecSetPropsAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(DecSetPropsAccountOpened)
            .set("account_number", from_="number")
            .set("customer_name", from_="owner.name")
            .set_value("balance", 42.0)
            .set_value("is_active", True)
            .set("opened_at", from_="timestamp")
        )
        (
            builder.from_(DecSetPropsMoneyDeposited)
            .set("balance", from_="amount")
            .set("last_transaction", from_="timestamp")
        )
```
