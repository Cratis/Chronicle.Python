```python
from cratis_chronicle import event_source


# Explicit name: Loan.
@event_source(name="Loan")
class BankLoanDefinition:
    pass


# Inferred name: ShoppingCart. The EventSource suffix is removed.
@event_source(description="A customer's shopping cart")
class ShoppingCartEventSource:
    pass


# Inferred name: Invoice, with no description or concurrency dimensions.
@event_source
class InvoiceEventSource:
    pass
```
