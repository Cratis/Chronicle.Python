```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="dotnet-client-shipping-address-recorded", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientCombineShippingAddressRecorded:
    full_address: str


@event_type(id="dotnet-client-shipping-address-recorded", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientCombineShippingAddressRecordedV1:
    street: str
    city: str


@event_type_migration(
    MigrationsDotnetClientCombineShippingAddressRecorded, MigrationsDotnetClientCombineShippingAddressRecordedV1
)
class MigrationsDotnetClientCombineShippingAddressRecordedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.combine("full_address", " ", "street", "city")

    def downcast(self, builder: MigrationBuilder) -> None:
        builder.split("street", "full_address", " ", 0).split("city", "full_address", " ", 1)
```
