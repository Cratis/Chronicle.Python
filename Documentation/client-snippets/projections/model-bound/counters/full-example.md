```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import add_from, count, decrement, event_type, increment, model_bound, subtract_from

# Events


@event_type
@dataclass
class MbCountersUserLoggedInFull:
    timestamp: datetime


@event_type
@dataclass
class MbCountersUserLoggedOutFull:
    timestamp: datetime


@event_type
@dataclass
class MbCountersPurchaseMade:
    amount: Decimal


@event_type
@dataclass
class MbCountersRefundIssued:
    amount: Decimal


# Read model


@model_bound
@dataclass
class MbCountersUserActivity:
    user_id: str = ""
    # Track login/logout counts
    total_logins: Annotated[int, count(MbCountersUserLoggedInFull)] = 0
    total_logouts: Annotated[int, count(MbCountersUserLoggedOutFull)] = 0
    # Track active sessions
    active_sessions: Annotated[
        int,
        increment(MbCountersUserLoggedInFull),
        decrement(MbCountersUserLoggedOutFull),
    ] = 0
    # Track transaction counts
    purchase_count: Annotated[int, count(MbCountersPurchaseMade)] = 0
    refund_count: Annotated[int, count(MbCountersRefundIssued)] = 0
    # Track transaction values
    net_spent: Annotated[
        Decimal,
        add_from(MbCountersPurchaseMade, "amount"),
        subtract_from(MbCountersRefundIssued, "amount"),
    ] = Decimal(0)
```
