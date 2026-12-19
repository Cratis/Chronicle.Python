```python
result = await event_log.append(event_source_id, OrderPlaced(customer_id, total))

for violation in result.constraint_violations:
    if violation.constraint_name == "SchemaValidation":
        print(f"Schema violation at {violation.details['path']}: {violation.message}")
```
