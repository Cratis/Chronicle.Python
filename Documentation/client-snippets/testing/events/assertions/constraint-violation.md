```python
from cratis_chronicle import AppendResult


def assert_unique_author_name_violated(result: AppendResult) -> None:
    assert any(violation.constraint_name == "UniqueAuthorName" for violation in result.constraint_violations)
```
