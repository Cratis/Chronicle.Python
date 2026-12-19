```python
# Look up the definition after registering it with the event store.
definition = store.event_sources.get("Account")
for stream in definition.streams:
    dimensions = stream.concurrency or definition.concurrency
    print(f"{definition.name}/{stream.name}: {dimensions.name}")
```
