```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(CamelCasingUserReadModel)
class CamelCasingUserProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CamelCasingUserRegistered)
```
