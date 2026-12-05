```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecSimpleUser)
class DecSimpleUserProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecSimpleUserCreated)
```
