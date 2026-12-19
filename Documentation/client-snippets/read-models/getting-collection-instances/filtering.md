```python
# This loads the collection before filtering and sorting locally.
accounts = await store.read_models.get_all_instances(Account)
high_value_accounts = sorted(
    (account for account in accounts if account.balance > threshold),
    key=lambda account: account.balance,
    reverse=True,
)

print(f"Found {len(high_value_accounts)} high-value accounts.")
```
