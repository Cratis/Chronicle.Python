```python
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from cratis_chronicle import event_type


@event_type
@dataclass
class EmployeeHiredForNestedContractEvents:
    name: str
    department: str


@event_type
@dataclass
class ContractStartedForNestedContractEvents:
    contract_id: UUID
    start_date: date
    end_date: date
    type: str


@event_type
@dataclass
class ContractExtendedForNestedContractEvents:
    new_end_date: date


@event_type
@dataclass
class ContractEndedForNestedContractEvents:
    pass
```
