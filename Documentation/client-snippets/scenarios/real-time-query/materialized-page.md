```python
# Read the first 20 stored copies of the registered book model.
books = await store.read_models.get_instances(ScenariosQueryBook, take=20)
```
