```python
# Account is a registered materialized read model.
accounts = await store.read_models.get_all_instances(Account)

for account in accounts:
    print(f"{account.name}: {account.balance:,.2f}")
```
