```python
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class ContractForNestedEmployee:
    contract_id: UUID
    start_date: date
    end_date: date
    type: str


@dataclass
class EmployeeWithNestedContract:
    name: str = ""
    department: str = ""
    active_contract: ContractForNestedEmployee | None = None


@projection(EmployeeWithNestedContract)
class EmployeeProjectionWithNestedContract:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(EmployeeHiredForNestedContractEvents)

        # Python maps individual contract fields with dotted paths and clears the contract with None.
        (
            builder.from_(ContractStartedForNestedContractEvents)
            .set("active_contract.contract_id", from_="contract_id")
            .set("active_contract.start_date", from_="start_date")
            .set("active_contract.end_date", from_="end_date")
            .set("active_contract.type", from_="type")
        )
        builder.from_(ContractExtendedForNestedContractEvents).set("active_contract.end_date", from_="new_end_date")
        builder.from_(ContractEndedForNestedContractEvents).set_value("active_contract", None)
```
