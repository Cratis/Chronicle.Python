```python
from dataclasses import dataclass, field


@dataclass
class GroupMember:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupWithMembers:
    name: str = ""
    description: str = ""
    members: list[GroupMember] = field(default_factory=list)
```
