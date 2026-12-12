```python
from cratis_chronicle import EventContext


def describe(context: EventContext) -> str:
    if context.branch is not None:
        return f"branch {context.branch.name}/{context.branch.id}"
    if context.rehearsal is not None:
        return f"rehearsal {context.rehearsal}"
    return "production"
```
