```python
from dataclasses import dataclass
from enum import Enum

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


class MigrationsDotnetClientDeclineReasonV1(Enum):
    INSUFFICIENT_FUNDS = 0
    CARD_EXPIRED = 1
    CARD_REPORTED = 2


class MigrationsDotnetClientDeclineReason(Enum):
    FUNDS = 0
    CARD = 1


@event_type(id="dotnet-client-payment-declined", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientPaymentDeclined:
    reason: MigrationsDotnetClientDeclineReason


@event_type(id="dotnet-client-payment-declined", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientPaymentDeclinedV1:
    reason: MigrationsDotnetClientDeclineReasonV1


@event_type_migration(MigrationsDotnetClientPaymentDeclined, MigrationsDotnetClientPaymentDeclinedV1)
class MigrationsDotnetClientPaymentDeclinedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.map_values(
            "reason",
            "reason",
            {
                MigrationsDotnetClientDeclineReasonV1.INSUFFICIENT_FUNDS: MigrationsDotnetClientDeclineReason.FUNDS,
                MigrationsDotnetClientDeclineReasonV1.CARD_EXPIRED: MigrationsDotnetClientDeclineReason.CARD,
                MigrationsDotnetClientDeclineReasonV1.CARD_REPORTED: MigrationsDotnetClientDeclineReason.CARD,
            },
        )

    def downcast(self, builder: MigrationBuilder) -> None:
        # CARD covers two old reasons. Pick the one to send back explicitly.
        builder.map_values(
            "reason",
            "reason",
            {
                MigrationsDotnetClientDeclineReason.FUNDS: MigrationsDotnetClientDeclineReasonV1.INSUFFICIENT_FUNDS,
                MigrationsDotnetClientDeclineReason.CARD: MigrationsDotnetClientDeclineReasonV1.CARD_EXPIRED,
            },
        )
```
