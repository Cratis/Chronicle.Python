```python
# Filter changes locally; a removal might not carry an instance.
async with store.read_models.watch(Order) as changes:
    async for change in changes:
        order = change.instance
        if order is not None and order.total_amount > threshold:
            print(f"{change.model_key}: {order.total_amount:,.2f}")
```
