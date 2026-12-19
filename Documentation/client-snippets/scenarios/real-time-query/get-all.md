```python
# ScenariosQueryBook is the registered materialized read model used for the single-instance read.
books = await store.read_models.get_all_instances(ScenariosQueryBook)
on_loan = [book for book in books if book.on_loan]
```
