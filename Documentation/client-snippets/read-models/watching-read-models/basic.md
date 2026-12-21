```python
# Order is a registered projection-backed or active reducer-backed read model.
async with store.read_models.watch(Order) as changes:
    async for change in changes:
        if not change.removed and change.instance is not None:
            print(f"{change.model_key}: {change.instance.status}")
```
