# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""A library: books are added, borrowed and returned. Run against a local development kernel."""

from __future__ import annotations

import asyncio
import dataclasses
import uuid
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import (
    ChronicleClient,
    ConcurrencyScope,
    ConstraintBuilder,
    EventContext,
    ProjectionBuilder,
    constraint,
    event_type,
    projection,
    reactor,
    reducer,
)


@event_type
@dataclass
class BookAdded:
    title: str
    author: str
    isbn: str


@event_type
@dataclass
class BookBorrowed:
    borrower: str


@event_type
@dataclass
class BookReturned:
    pass


@dataclass
class BookLoans:
    title: str = ""
    on_loan: bool = False
    times_borrowed: int = 0


@dataclass
class Book:
    title: str = ""
    author: str = ""
    times_borrowed: int = 0
    last_borrower: str = ""
    added: datetime | None = None


@reducer(BookLoans)
class BookLoansReducer:
    def added(self, event: BookAdded, current: BookLoans | None) -> BookLoans:
        return BookLoans(title=event.title)

    def borrowed(self, event: BookBorrowed, current: BookLoans | None) -> BookLoans | None:
        return (
            dataclasses.replace(current, on_loan=True, times_borrowed=current.times_borrowed + 1) if current else None
        )

    def returned(self, event: BookReturned, current: BookLoans | None) -> BookLoans | None:
        return dataclasses.replace(current, on_loan=False) if current else None


@projection(Book)
class BookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(BookAdded).set("title").set("author").set("added", from_context="occurred")
        builder.from_(BookBorrowed).increment("times_borrowed").set("last_borrower", from_="borrower")


@constraint
class UniqueIsbn:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("unique-isbn").on(BookAdded, "isbn")


@reactor
class LoanNotifications:
    seen: list[str] = []

    async def borrowed(self, event: BookBorrowed, context: EventContext) -> None:
        LoanNotifications.seen.append(f"{context.event_source_id} borrowed by {event.borrower}")


async def main() -> None:
    async with ChronicleClient("chronicle://localhost:35000") as client:
        store = await client.get_event_store(f"library-{uuid.uuid4().hex[:8]}")
        book_id = uuid.uuid4()
        isbn = uuid.uuid4().hex

        added = await store.event_log.append(book_id, BookAdded("Dune", "Frank Herbert", isbn))
        print("appended at", added.raise_if_failed().sequence_number)

        duplicate = await store.event_log.append(uuid.uuid4(), BookAdded("Dune", "Frank Herbert", isbn))
        print(
            "duplicate isbn refused:",
            not duplicate.is_success,
            [v.constraint_name for v in duplicate.constraint_violations],
        )

        tail = await store.event_log.get_tail_sequence_number(event_source_id=book_id)
        stale = await store.event_log.append(book_id, BookBorrowed("ada"), concurrency_scope=ConcurrencyScope(tail))
        print("borrow at tail:", stale.is_success)
        conflict = await store.event_log.append(book_id, BookBorrowed("bob"), concurrency_scope=ConcurrencyScope(tail))
        print("borrow with stale tail refused:", not conflict.is_success)
        await store.event_log.append(book_id, BookReturned())

        events = await store.event_log.get_for_event_source_id(book_id)
        print("events:", [type(e.content).__name__ for e in events])

        await asyncio.sleep(3)
        print("reducer:", await store.read_models.get_instance_by_key(BookLoans, str(book_id)))
        print("projection:", await store.read_models.get_instance_by_key(Book, str(book_id)))
        print("reactor:", LoanNotifications.seen)


if __name__ == "__main__":
    asyncio.run(main())
