```python
from cratis_chronicle import EventStore


# Call this handler with integers parsed from the request's query parameters.
async def get_orders(store: EventStore, page: int = 0, page_size: int = 20) -> list[Order]:
    if page < 0 or not 1 <= page_size <= 100:
        raise ValueError("Page must be nonnegative; page size must be between 1 and 100.")
    skip = page * page_size
    if skip > 2**31 - 1:
        raise ValueError("Page offset is too large.")

    return await store.read_models.get_instances(Order, skip=skip, take=page_size)
```
