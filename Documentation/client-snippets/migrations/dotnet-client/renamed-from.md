```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="dotnet-client-customer-registered", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientRenamedFromCustomerRegistered:
    email: str


@event_type(id="dotnet-client-customer-registered", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientRenamedFromCustomerRegisteredV1:
    email_address: str


@event_type_migration(
    MigrationsDotnetClientRenamedFromCustomerRegistered, MigrationsDotnetClientRenamedFromCustomerRegisteredV1
)
class MigrationsDotnetClientRenamedFromCustomerRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("email", "email_address")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("email_address", "email")
```
