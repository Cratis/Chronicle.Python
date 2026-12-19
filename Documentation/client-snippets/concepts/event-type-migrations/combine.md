```python
from dataclasses import dataclass

from cratis_chronicle import MigrationBuilder, event_type, event_type_migration


@event_type(id="shipping-address-recorded", generation=2)
@dataclass(frozen=True)
class MigrationsCombineShippingAddressRecorded:
    formatted_address: str


@event_type(id="shipping-address-recorded", generation=1)
@dataclass(frozen=True)
class MigrationsCombineShippingAddressRecordedV1:
    street: str
    city: str


@event_type_migration(MigrationsCombineShippingAddressRecorded, MigrationsCombineShippingAddressRecordedV1)
class MigrationsCombineShippingAddressRecordedMigration:
    def upcast(self, builder: MigrationBuilder) -> None:
        builder.combine("formatted_address", " ", "street", "city")

    def downcast(self, builder: MigrationBuilder) -> None:
        (builder.split("street", "formatted_address", " ", 0).split("city", "formatted_address", " ", 1))
```
