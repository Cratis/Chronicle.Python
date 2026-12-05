```python
import dataclasses
from dataclasses import dataclass

from cratis_chronicle import EventContext, reducer


@dataclass
class ChoosingStyleBookStatusReducerModel:
    id: str = ""
    title: str | None = None
    isbn: str | None = None
    is_borrowed: bool = False
    borrowed_by: str | None = None


# A method handles the event type its first parameter is annotated with; the method name is free.
@reducer(ChoosingStyleBookStatusReducerModel)
class ChoosingStyleBookStatusReducer:
    def registered(
        self,
        event: ChoosingStyleBookRegistered,
        current: ChoosingStyleBookStatusReducerModel | None,
        context: EventContext,
    ) -> ChoosingStyleBookStatusReducerModel:
        return ChoosingStyleBookStatusReducerModel(context.event_source_id, event.title, event.isbn)

    def borrowed(
        self,
        event: ChoosingStyleBookBorrowed,
        current: ChoosingStyleBookStatusReducerModel | None,
        context: EventContext,
    ) -> ChoosingStyleBookStatusReducerModel:
        state = current or ChoosingStyleBookStatusReducerModel()
        return dataclasses.replace(
            state, id=context.event_source_id, is_borrowed=True, borrowed_by=event.member_name
        )

    def returned(
        self,
        event: ChoosingStyleBookReturned,
        current: ChoosingStyleBookStatusReducerModel | None,
        context: EventContext,
    ) -> ChoosingStyleBookStatusReducerModel:
        state = current or ChoosingStyleBookStatusReducerModel()
        return dataclasses.replace(state, id=context.event_source_id, is_borrowed=False, borrowed_by=None)
```
