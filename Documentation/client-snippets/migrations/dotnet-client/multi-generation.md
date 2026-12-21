```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="dotnet-client-multi-gen-person-registered", generation=3)
@dataclass(frozen=True)
class MigrationsDotnetClientMultiGenPersonRegistered:
    email: str
    first_name: str
    last_name: str


@event_type(id="dotnet-client-multi-gen-person-registered", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientMultiGenPersonRegisteredV2:
    email: str
    name: str


@event_type(id="dotnet-client-multi-gen-person-registered", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientMultiGenPersonRegisteredV1:
    email_address: str
    name: str


@event_type_migration(
    MigrationsDotnetClientMultiGenPersonRegisteredV2, MigrationsDotnetClientMultiGenPersonRegisteredV1
)
class MigrationsDotnetClientMultiGenPersonRegisteredV1ToV2:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("email", "email_address")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("email_address", "email")


@event_type_migration(MigrationsDotnetClientMultiGenPersonRegistered, MigrationsDotnetClientMultiGenPersonRegisteredV2)
class MigrationsDotnetClientMultiGenPersonRegisteredV2ToV3:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.split("first_name", "name", " ", 0).split("last_name", "name", " ", 1)

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("name", " ", "first_name", "last_name")
```
