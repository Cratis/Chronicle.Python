```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, MigrationBuilder, event_type, event_type_migration


@event_type(id="person-registered", generation=1)
@dataclass(frozen=True)
class Previous:
    old_name: str


@event_type(id="person-registered", generation=2)
@dataclass(frozen=True)
class Current:
    new_name: str


@event_type_migration(Current, Previous)
class PlainRename:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("new_name", "old_name")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.renamed_from("old_name", "new_name")


# Pass these artifacts to ChronicleClient to register only the selected classes.
artifacts = Artifacts.of([Previous, Current, PlainRename])
```
