```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="validation-book-added", generation=1)
@dataclass
class ValidationBookAddedV1:
    name: str


@event_type(id="validation-book-added", generation=2)
@dataclass
class ValidationBookAdded:
    title: str


@event_type_migration(ValidationBookAdded, ValidationBookAddedV1)
class ValidationBookAddedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("title", "name")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("name", "title")


# Python leaves kernel generation validation enabled; no client setting is needed.
await store.event_types.register(
    ValidationBookAddedV1, ValidationBookAdded, migrations=[ValidationBookAddedMigration()]
)
```
