```python
from cratis_chronicle import AppendResult


def assert_concurrency_violation(result: AppendResult) -> None:
    assert result.concurrency_violations


def assert_no_concurrency_violation(result: AppendResult) -> None:
    assert not result.concurrency_violations
```
