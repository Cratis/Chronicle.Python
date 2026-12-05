```python
from datetime import date


# Chronicle does not impose a format for an event stream id. Keep the convention in one place.
def transaction_stream_for_month(day: date) -> str:
    return f"{day.year:04}-{day.month:02}"
```
