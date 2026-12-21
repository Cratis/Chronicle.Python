```python
from dataclasses import dataclass
from enum import Enum

from cratis_chronicle import MigrationBuilder, ValueMapBuilder, event_type, event_type_migration


class MigrationsDotnetClientPaymentStatusV1(Enum):
    PENDING = 0
    SETTLED = 1


class MigrationsDotnetClientPaymentStatus(Enum):
    AWAITING = 10
    COMPLETED = 11


@event_type(id="dotnet-client-payment-processed", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientPaymentProcessed:
    status: MigrationsDotnetClientPaymentStatus


@event_type(id="dotnet-client-payment-processed", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientPaymentProcessedV1:
    status: MigrationsDotnetClientPaymentStatusV1


@event_type_migration(MigrationsDotnetClientPaymentProcessed, MigrationsDotnetClientPaymentProcessedV1)
class MigrationsDotnetClientPaymentProcessedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        pass  # The shared map covers status in both directions.

    def downcast(self, builder: MigrationBuilder) -> None:
        pass

    def map_values(self, builder: ValueMapBuilder) -> None:
        builder.for_property(
            "status",
            "status",
            {
                MigrationsDotnetClientPaymentStatusV1.PENDING: MigrationsDotnetClientPaymentStatus.AWAITING,
                MigrationsDotnetClientPaymentStatusV1.SETTLED: MigrationsDotnetClientPaymentStatus.COMPLETED,
            },
        )
```
