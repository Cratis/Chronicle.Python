```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber, event_type


@event_type
@dataclass
class ProjectRenamed:
    name: str


# Capture this BEFORE you load the form data, then return it with the form. Load the data from the
# event log, never from a materialized read model.
async def get_revision(event_log: EventSequence, project_id: str) -> int:
    # A project with no events has no tail: EventSequenceNumber.UNAVAILABLE.
    return await event_log.get_tail_sequence_number(event_source_id=project_id)


async def rename(event_log: EventSequence, project_id: str, name: str, revision_the_user_saw: int) -> bool:
    # Reject if anyone renamed the project after the revision the user saw.
    if revision_the_user_saw == EventSequenceNumber.UNAVAILABLE:
        # No matching event had been appended when the user loaded the form.
        scope = ConcurrencyScope(event_types=(ProjectRenamed,), expects_no_matching_event=True)
    else:
        scope = ConcurrencyScope(revision_the_user_saw, event_types=(ProjectRenamed,))

    result = await event_log.append(project_id, ProjectRenamed(name), concurrency_scope=scope)
    return result.is_success
```
