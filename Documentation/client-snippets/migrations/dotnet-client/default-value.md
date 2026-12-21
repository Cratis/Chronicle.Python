```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="dotnet-client-task-created", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientDefaultValueTaskCreated:
    title: str
    status: str
    retry_count: int
    enabled: bool


@event_type(id="dotnet-client-task-created", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientDefaultValueTaskCreatedV1:
    title: str


@event_type_migration(MigrationsDotnetClientDefaultValueTaskCreated, MigrationsDotnetClientDefaultValueTaskCreatedV1)
class MigrationsDotnetClientDefaultValueTaskCreatedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.default_value("status", "active").default_value("retry_count", 0).default_value("enabled", True)

    def downcast(self, builder: MigrationBuilder) -> None:
        # Status, RetryCount, and Enabled did not exist in generation 1 — nothing to map back
        pass
```
