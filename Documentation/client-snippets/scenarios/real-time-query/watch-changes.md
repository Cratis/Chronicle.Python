```python
async with store.read_models.watch(ScenariosQueryBook) as changes:
    async for change in changes:
        if not change.removed and change.instance is not None:
            print(f"{change.model_key}: on loan = {change.instance.on_loan}")
```
