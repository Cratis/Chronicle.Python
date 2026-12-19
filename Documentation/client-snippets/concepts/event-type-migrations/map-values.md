```python
from dataclasses import dataclass
from enum import Enum

from cratis_chronicle import MigrationBuilder, ValueMapBuilder, event_type, event_type_migration


class MigrationsSubscriptionStateV1(Enum):
    UNKNOWN = 0
    ACTIVE = 1
    CANCELLED = 2


class MigrationsSubscriptionState(Enum):
    UNSPECIFIED = 100
    RUNNING = 101
    STOPPED = 102


@event_type(id="subscription-state-changed", generation=2)
@dataclass(frozen=True)
class MigrationsSubscriptionStateChanged:
    state: MigrationsSubscriptionState


@event_type(id="subscription-state-changed", generation=1)
@dataclass(frozen=True)
class MigrationsSubscriptionStateChangedV1:
    state: MigrationsSubscriptionStateV1


@event_type_migration(MigrationsSubscriptionStateChanged, MigrationsSubscriptionStateChangedV1)
class MigrationsSubscriptionStateChangedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        pass  # The shared map covers state in both directions.

    def downcast(self, builder: MigrationBuilder) -> None:
        pass

    def map_values(self, builder: ValueMapBuilder) -> None:
        builder.for_property(
            "state",
            "state",
            {
                MigrationsSubscriptionStateV1.UNKNOWN: MigrationsSubscriptionState.UNSPECIFIED,
                MigrationsSubscriptionStateV1.ACTIVE: MigrationsSubscriptionState.RUNNING,
                MigrationsSubscriptionStateV1.CANCELLED: MigrationsSubscriptionState.STOPPED,
            },
        )
```
