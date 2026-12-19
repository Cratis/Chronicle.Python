```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="validation-author-registered", generation=2)
@dataclass(frozen=True)
class MigrationsValidationAuthorRegistered:
    name: str
    status: str


@event_type(id="validation-author-registered", generation=1)
@dataclass(frozen=True)
class MigrationsValidationAuthorRegisteredV1:
    name: str


@event_type_migration(MigrationsValidationAuthorRegistered, MigrationsValidationAuthorRegisteredV1)
class MigrationsValidationAuthorRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.default_value("status", "active")

    def downcast(self, builder: MigrationBuilder) -> None:
        # Status does not exist in gen 1 — no mapping needed
        pass
```
