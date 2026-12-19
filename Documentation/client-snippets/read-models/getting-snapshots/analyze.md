```python
# Order is a registered projection-backed read model and order_id is its key.
snapshots = await store.read_models.get_snapshots_by_key(Order, order_id)

for snapshot in snapshots:
    print(f"Snapshot at {snapshot.occurred}:")
    print(f"  Correlation ID: {snapshot.correlation_id}")
    print(f"  Event count: {len(snapshot.events)}")
    print(f"  State: {snapshot.instance}")
```
