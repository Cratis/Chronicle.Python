```python
# Read three successive pages of the stored Order model.
for page_number in range(3):
    orders = await store.read_models.get_instances(Order, skip=page_number * 20, take=20)
    print(f"Page {page_number + 1}: {len(orders)} orders")
```
