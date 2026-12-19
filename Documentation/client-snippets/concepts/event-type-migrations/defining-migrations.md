```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="author-registered", generation=2)
@dataclass(frozen=True)
class MigrationsAuthorRegistered:
    first_name: str
    last_name: str


@event_type(id="author-registered", generation=1)
@dataclass(frozen=True)
class MigrationsAuthorRegisteredV1:
    name: str


@event_type_migration(MigrationsAuthorRegistered, MigrationsAuthorRegisteredV1)
class MigrationsAuthorRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.split("first_name", "name", " ", 0).split("last_name", "name", " ", 1)

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("name", " ", "first_name", "last_name")
```
