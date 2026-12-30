```python
status = await store.read_models.get_instance_by_key(BookStatus, book_id)

if status is not None:
    print(f"{status.title}: {status.borrowed_by if status.is_borrowed else 'on the shelf'}")
```
