```python
# Order is a registered projection-backed read model and order_id is its key.
snapshots = await store.read_models.get_snapshots_by_key(Order, order_id)

print(f"Found {len(snapshots)} snapshots.")
```
