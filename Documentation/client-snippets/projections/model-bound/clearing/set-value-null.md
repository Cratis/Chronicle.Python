```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbClearingInvoiceIssued:
    reference: str


@event_type
@dataclass
class MbClearingInvoiceVoided:
    pass


@dataclass
class MbClearingInvoice:
    id: str = ""
    reference: str | None = None


# Python defines this mapping in a fluent projection, not on the read model.
@projection(MbClearingInvoice)
class MbClearingInvoiceProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbClearingInvoiceIssued).set_from_event_source_id("id")
        builder.from_(MbClearingInvoiceVoided).set_value("reference", None)
```
