```python
# Order is a registered materialized read model. The default is up to 50 instances.
orders = await store.read_models.get_instances(Order)
```
