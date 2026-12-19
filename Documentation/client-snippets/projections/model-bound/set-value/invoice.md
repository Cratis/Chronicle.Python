```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from, set_value


@event_type
@dataclass
class MbSetValueInvoiceIssued:
    amount: Decimal


@event_type
@dataclass
class MbSetValueInvoicePaid:
    pass


@model_bound
@dataclass
class MbSetValueInvoice:
    id: str = ""
    amount: Annotated[Decimal, set_from(MbSetValueInvoiceIssued, "amount")] = Decimal(0)
    status: Annotated[
        str,
        set_value(MbSetValueInvoiceIssued, "issued"),
        set_value(MbSetValueInvoicePaid, "paid"),
    ] = ""
```
