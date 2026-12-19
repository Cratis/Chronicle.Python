```python
# Order is a registered materialized read model. Exiting the context closes the stream.
async with store.read_models.observe(Order) as collections:
    async for orders in collections:
        print(f"Current orders: {len(orders)}")
```
