```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(AuditEntryWithCompositeKey)
class AuditEntryProjectionWithCompositeKey:
    def define(self, builder: ProjectionBuilder) -> None:
        audit_key = "$composite(userId=userId,timestamp=$eventContext(occurred))"
        builder.from_(CompositeUserAction, key=audit_key)
```
