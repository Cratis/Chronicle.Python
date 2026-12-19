```python
# Order is maintained by a projection, so the kernel can replay its history.
orders = await store.read_models.get_all_instances(Order, event_count=1_000)

print(f"Replayed {len(orders)} orders from the capped history.")
```
