```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbClearingContractSigned:
    title: str
    notice_given: str


@event_type
@dataclass
class MbClearingNoticeWithdrawn:
    pass


@event_type
@dataclass
class MbClearingContractEnded:
    pass


@dataclass
class MbClearingContract:
    title: str = ""
    notice_given: str | None = None


@dataclass
class MbClearingEmployee:
    id: str = ""
    contract: MbClearingContract | None = None


# For an active contract, Python clears its notice by property path, without a nested scope.
@projection(MbClearingEmployee)
class MbClearingEmployeeProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbClearingContractSigned).set("contract.title", from_="title").set(
            "contract.notice_given", from_="notice_given"
        )
        builder.from_(MbClearingNoticeWithdrawn).set_value("contract.notice_given", None)
        builder.from_(MbClearingContractEnded).set_value("contract", None)
```
