```python
# Python accepts integers; these are application constants, not Chronicle types.
FIRST_OFFSET = 0
DEFAULT_PAGE_SIZE = 50

orders = await store.read_models.get_instances(Order, skip=FIRST_OFFSET, take=DEFAULT_PAGE_SIZE)
```
