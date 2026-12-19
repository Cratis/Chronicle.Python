```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="dotnet-client-person-registered", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientSplitPersonRegistered:
    first_name: str
    last_name: str


@event_type(id="dotnet-client-person-registered", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientSplitPersonRegisteredV1:
    full_name: str


@event_type_migration(MigrationsDotnetClientSplitPersonRegistered, MigrationsDotnetClientSplitPersonRegisteredV1)
class MigrationsDotnetClientSplitPersonRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.split("first_name", "full_name", " ", 0).split("last_name", "full_name", " ", 1)

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("full_name", " ", "first_name", "last_name")
```
