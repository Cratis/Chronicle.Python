```python
from cratis_chronicle import EventStore, PartitionRetryOutcome


async def retry_invitation_mail_partition(store: EventStore, partition: str) -> PartitionRetryOutcome | None:
    observer_id = "InvitationMailReactor"  # Use the reactor's registered observer ID.
    failures = await store.observers.get_failed_partitions(observer_id)
    if not any(failure.partition == partition and not failure.is_resolved for failure in failures):
        return None

    # The outcome describes the request, not whether recovery finished.
    return await store.observers.retry_partition(observer_id, partition)
```
