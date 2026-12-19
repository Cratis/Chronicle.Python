```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@dataclass(frozen=True)
class MigrationsDotnetClientNestedPrice:
    amount: Decimal
    description: str


@dataclass(frozen=True)
class MigrationsDotnetClientNestedPriceV1:
    amount: Decimal


@event_type(id="dotnet-client-nested-price-set", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientNestedPriceSet:
    price: MigrationsDotnetClientNestedPrice


@event_type(id="dotnet-client-nested-price-set", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientNestedPriceSetV1:
    price: MigrationsDotnetClientNestedPriceV1


@event_type_migration(MigrationsDotnetClientNestedPriceSet, MigrationsDotnetClientNestedPriceSetV1)
class MigrationsDotnetClientNestedPriceSetMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.default_value("price.description", "unspecified")

    def downcast(self, builder: MigrationBuilder) -> None:
        # Description does not exist in generation 1 - the schema drops it on the way back
        pass
```
