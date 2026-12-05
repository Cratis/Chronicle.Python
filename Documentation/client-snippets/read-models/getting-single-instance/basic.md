```python
account = await store.read_models.get_instance_by_key(AccountInfo, str(account_id))

if account is not None:
    print(f"{account.name}: {account.balance:.2f}")
```
