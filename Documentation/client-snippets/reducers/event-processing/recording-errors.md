```python
from dataclasses import dataclass

from cratis_chronicle import event_type, reducer


@event_type
@dataclass
class InvalidDataDetected:
    reason: str


@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str]


@reducer(ValidationResult)
class ValidationResultReducer:
    def detected(self, event: InvalidDataDetected, current: ValidationResult | None) -> ValidationResult:
        errors = [*(current.errors if current else []), event.reason]
        return ValidationResult(False, errors)
```
