```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="payment-processed", generation=2)
@dataclass(frozen=True)
class MigrationsRenamePaymentProcessed:
    amount: Decimal


@event_type(id="payment-processed", generation=1)
@dataclass(frozen=True)
class MigrationsRenamePaymentProcessedV1:
    old_amount: Decimal


@event_type_migration(MigrationsRenamePaymentProcessed, MigrationsRenamePaymentProcessedV1)
class MigrationsRenamePaymentProcessedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("amount", "old_amount")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("old_amount", "amount")
```
