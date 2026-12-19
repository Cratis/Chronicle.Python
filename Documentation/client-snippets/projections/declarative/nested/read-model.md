```python
from dataclasses import dataclass


@dataclass
class CommandItemForNestedCommand:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommand:
    name: str = ""
    command: CommandItemForNestedCommand | None = None
```
