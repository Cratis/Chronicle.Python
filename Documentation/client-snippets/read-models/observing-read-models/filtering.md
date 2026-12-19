```python
# The filter runs in the client after each collection arrives.
async with store.read_models.observe(Order, filter=lambda order: order.status == "confirmed") as collections:
    async for orders in collections:
        print(f"Confirmed orders: {len(orders)}")
```
