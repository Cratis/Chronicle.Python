```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="order-shipped", generation=2)
@dataclass(frozen=True)
class MigrationsDefaultValueOrderShipped:
    tracking_number: str
    retry_count: int
    description: str


@event_type(id="order-shipped", generation=1)
@dataclass(frozen=True)
class MigrationsDefaultValueOrderShippedV1:
    tracking_number: str


@event_type_migration(MigrationsDefaultValueOrderShipped, MigrationsDefaultValueOrderShippedV1)
class MigrationsDefaultValueOrderShippedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.default_value("retry_count", 42).default_value("description", "default string")

    def downcast(self, builder: MigrationBuilder) -> None:
        # RetryCount and Description did not exist in generation 1 — nothing to map back
        pass
```
