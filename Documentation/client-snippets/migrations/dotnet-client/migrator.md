```python
from cratis_chronicle import MigrationBuilder, event_type_migration


@event_type_migration(MigrationsDotnetClientAuthorRegistered, MigrationsDotnetClientAuthorRegisteredV1)
class MigrationsDotnetClientAuthorRegisteredMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.split("first_name", "name", " ", 0).split("last_name", "name", " ", 1)

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.combine("name", " ", "first_name", "last_name")
```
