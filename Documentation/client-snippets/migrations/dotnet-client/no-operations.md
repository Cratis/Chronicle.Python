```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@dataclass(frozen=True)
class MigrationsDotnetClientOptionalNote:
    text: str
    author: str | None = None


@dataclass(frozen=True)
class MigrationsDotnetClientOptionalNoteV1:
    text: str


@event_type(id="dotnet-client-optional-note-added", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientNoteAdded:
    note: MigrationsDotnetClientOptionalNote


@event_type(id="dotnet-client-optional-note-added", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientNoteAddedV1:
    note: MigrationsDotnetClientOptionalNoteV1


@event_type_migration(MigrationsDotnetClientNoteAdded, MigrationsDotnetClientNoteAddedV1)
class MigrationsDotnetClientNoteAddedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        pass

    def downcast(self, builder: MigrationBuilder) -> None:
        pass
```
