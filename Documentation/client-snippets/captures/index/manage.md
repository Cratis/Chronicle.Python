```python
declaration = """
capture InvoiceCapture
  source api
    api InvoicingApi
    route /invoices
    poll 10m
  key id
  append InvoiceStatusChanged
    when status
    status = $.status
"""
capture_id = "5d9c3a54-3e1e-4b8f-a0c8-1f6c2b9d7e10"

# Check the declaration without saving anything
problems = await event_store.captures.validate(declaration)

# Save it and start it. Repeating this leaves a running capture with the same declaration alone.
result = await event_store.captures.register(capture_id, declaration)
if not result.is_success:
    for message in result.messages:
        print(message)

# Inspect what it appended, most recent first
for event in await event_store.captures.captured_events("InvoiceCapture", 20):
    print(event.sequence_number, event.event_type_id)

# List, stop and delete
for held in await event_store.captures.get_all():
    print(held.name, held.status)
await event_store.captures.stop(capture_id)
await event_store.captures.delete(capture_id)
```
