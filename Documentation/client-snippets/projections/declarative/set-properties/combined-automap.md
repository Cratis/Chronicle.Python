```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecSetPropsAccount)
class DecSetPropsCombinedAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Matching property names map automatically; set() adds the mappings that differ.
        (
            builder.from_(DecSetPropsAccountOpened)
            .set("customer_name", from_="owner.name")  # nested event property
            .set_value("is_active", True)  # constant
        )
        builder.from_(DecSetPropsMoneyDeposited)  # auto-maps every matching property
```
