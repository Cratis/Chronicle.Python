```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbClearingFluentNoted:
    note: str


@event_type
@dataclass
class MbClearingFluentNoteCleared:
    pass


@event_type
@dataclass
class MbClearingFluentSummarised:
    headline: str
    note: str


@event_type
@dataclass
class MbClearingFluentSummaryNoteCleared:
    pass


@event_type
@dataclass
class MbClearingFluentTaskAdded:
    task_id: str
    title: str
    note: str


@event_type
@dataclass
class MbClearingFluentTaskNoteCleared:
    task_id: str


@dataclass
class MbClearingFluentSummary:
    headline: str = ""
    note: str | None = None


@dataclass
class MbClearingFluentTask:
    id: str = ""
    title: str = ""
    note: str | None = None


@dataclass
class MbClearingFluentProject:
    id: str = ""
    note: str | None = None
    summary: MbClearingFluentSummary | None = None
    tasks: list[MbClearingFluentTask] = field(default_factory=list)


@projection(MbClearingFluentProject)
class MbClearingFluentProjectProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(MbClearingFluentNoted).set_from_event_source_id("id").set("note")
        builder.from_(MbClearingFluentNoteCleared).set_value("note", None)
        builder.from_(MbClearingFluentSummarised).set("summary.headline", from_="headline").set(
            "summary.note", from_="note"
        )
        builder.from_(MbClearingFluentSummaryNoteCleared).set_value("summary.note", None)

        tasks = builder.children("tasks", identified_by="id")
        tasks.from_(MbClearingFluentTaskAdded, key="task_id").set("title").set("note")
        tasks.from_(MbClearingFluentTaskNoteCleared, key="task_id").set_value("note", None)
```
