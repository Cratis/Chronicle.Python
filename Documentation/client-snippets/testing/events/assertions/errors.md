```python
from cratis_chronicle import AppendResult


def assert_append_has_errors(result: AppendResult) -> None:
    assert result.errors


def assert_append_has_no_errors(result: AppendResult) -> None:
    assert not result.errors
```
