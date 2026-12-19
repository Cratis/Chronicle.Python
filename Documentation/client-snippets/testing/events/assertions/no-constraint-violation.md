```python
from cratis_chronicle import AppendResult


def assert_no_constraint_violations(result: AppendResult) -> None:
    assert not result.constraint_violations
```
