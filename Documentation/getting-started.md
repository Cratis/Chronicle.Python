---
title: Get started with the Python client
description: Add cratis-chronicle to a Python project, connect to a local Chronicle kernel, append events, and build read models with reducers, projections and reactors.
---

Chronicle.Python is the async-first Python client for Cratis Chronicle. You describe events as
dataclasses, append them to the event log, and let reducers, projections and reactors build read models and side
effects from them. It is not published to PyPI.

The snippets below are excerpts of [`Samples/library`](https://github.com/Cratis/Chronicle.Python/blob/main/Samples/library/main.py), which runs all of them
against a local kernel.

## Install

You need Python 3.10 or newer and Git. Add the client as a dependency from GitHub, as in
[Add it to your project](https://github.com/Cratis/Chronicle.Python#add-it-to-your-project):

```shell
python -m pip install "cratis-chronicle @ git+https://github.com/Cratis/Chronicle.Python@main"
```

The generated contracts (`cratis-chronicle-contracts`) are installed straight from the
[Chronicle repository](https://github.com/Cratis/Chronicle/tree/main/Source/Clients/Python); their build generates the
gRPC stubs, so the install needs network access to GitHub.

## Run a kernel

```shell
docker run --rm -p 127.0.0.1:35000:35000 cratis/chronicle:latest-development
```

The development image accepts the development client credentials that a connection string without credentials uses,
and presents a self-signed certificate the client trusts by default (`skipTlsValidation=true`). Everything is lost
when the container stops. See [Connection strings](connection-strings.md) for the grammar.

## Events

An event is a class decorated with `@event_type`, usually a dataclass. The event type id defaults to the class name
and the generation to 1:

```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class BookAdded:
    title: str
    author: str
    isbn: str


@event_type(id="book-borrowed", generation=1)
@dataclass
class BookBorrowed:
    borrower: str
```

Attributes travel camelCased (`first_name` becomes `firstName`), like the .NET client writes them. UUIDs,
datetimes, dates, times, timedeltas, decimals, enums, lists, dicts, nested dataclasses and concepts are supported.
A concept is a single-value dataclass decorated with `@concept`; it travels as the value it wraps.

## Connect and append

```python
import asyncio
import uuid

from cratis_chronicle import ChronicleClient


async def main() -> None:
    async with ChronicleClient("chronicle://localhost:35000") as client:
        store = await client.get_event_store("library")
        book_id = uuid.uuid4()

        result = await store.event_log.append(book_id, BookAdded("Dune", "Frank Herbert", "978-0441013593"))
        result.raise_if_failed()

        for event in await store.event_log.get_for_event_source_id(book_id):
            print(event.context.sequence_number, event.content)


asyncio.run(main())
```

`get_event_store` creates the event store and namespace (`Default` unless you name another) and registers the
artifacts: by default every decorated class in an imported module. Pass `artifacts=Artifacts.discover("library")` to
import a package first, or `Artifacts.of([...])` to list exactly what to register.

An append that breaks a constraint or a concurrency scope is reported on the result rather than raised:
check `result.is_success`, inspect `constraint_violations` and `concurrency_violations`, or call
`raise_if_failed()`. `append_many` appends several events for one event source atomically.

### Kernel compatibility

When the client first connects, it sends its version and the installed gRPC contracts to the kernel before opening
a session. If the kernel reports a mismatch, `connect()` (or entering `async with`) raises `IncompatibleServerError`
with the client and server versions and the incompatibilities the kernel found.

For an older kernel without the compatibility RPC, the client checks its legacy service schema instead. If that
schema cannot be retrieved, the client logs a warning and tries to connect without verifying compatibility. Pass
`skip_compatibility_check=True` to `ChronicleClient` only if you know the versions work together and want to bypass
both checks.

### Adding a field to an event type

The kernel refuses a text, list or object field added to an event generation it already knows, unless the field is
nullable or has a default the client sends. Pass `propose_declared_defaults=True` to send the defaults declared on your
event dataclasses:

```python
async with ChronicleClient("chronicle://localhost:35000", propose_declared_defaults=True) as client:
    store = await client.get_event_store("library")
```

The kernel records the default of the added field and fills it in when older events are read. A recorded default is
permanent: registering the same generation with a different default raises `ChronicleCommandError`. Use a new generation
to change it. The setting is off by default, and then no defaults are sent. It needs Chronicle 19.270.0 or later.

### Static event tags

Use `@tag` to label every occurrence of an event type without repeating the label at each append. Pass `tags=`
for labels that apply only to a particular append:

```python
from dataclasses import dataclass

from cratis_chronicle import event_type, tag


@tag("library", "loans")
@event_type
@dataclass
class LoanStarted:
    borrower: str


result = await store.event_log.append(book_id, LoanStarted("reader"), tags=("imported",))
result.raise_if_failed()
```

All four append methods combine static and per-call tags, with static tags first and duplicates removed when
static tags are present. A batch includes static tags from every event type in the batch. When reading back an
event, find its tags in `event.context.tags`.

### Named event tags

Use `NamedTag` when a tag needs both a name and a value, such as the channel where a loan started:

```python
from cratis_chronicle import NamedTag

result = await store.event_log.append(book_id, LoanStarted("reader"), named_tags=[NamedTag("channel", "desk")])
result.raise_if_failed()
```

All four append methods accept `named_tags=` alongside plain `tags=`. In a batch, the named tags apply to every
event. Names must not be blank, and values may be empty strings. Both are case-sensitive and preserved as written;
repeated name/value pairs are included only once. Read them back from `event.context.named_tags`.

### Retrying an append safely

Use `append_once` when you might retry an append without knowing whether it reached Chronicle. Choose a nonblank
key for the operation once, then reuse it with the same event and event source on every retry. Keys must be unique
within an event sequence in an event store namespace. Chronicle retains keys to recognize retries, so keep personal
data out of them.

```python
from cratis_chronicle import AppendOutcome

operation_id = str(uuid.uuid4())  # Generate once, not on retry.
result = await store.event_log.append_once(book_id, BookBorrowed("ada"), idempotency_key=operation_id)
result.raise_if_failed()
if result.outcome is AppendOutcome.ALREADY_APPENDED:
    print("Already recorded at", result.sequence_number)
```

`COMMITTED` means the call wrote a new event. `ALREADY_APPENDED` returns the original sequence number without
writing another event. `ALREADY_APPENDED_AFTER_ERASURE` is also a successful retry, but it does not restore
erased data. `UNKNOWN` is an outcome from a newer kernel that this client does not recognize; the event may have
been written, and the sequence number is still reported. If Chronicle rejects a key because it already identifies a different event, inspect
`result.idempotency_conflicts` for the existing sequence number and the reason for the refusal.

For one event source with several events, pass `(event, idempotency_key)` pairs to `append_many_once`.
The result's `outcomes` and `sequence_numbers` are in input order on success. A retry can return existing
sequence numbers for some keys and commit the remaining events in one batch. Both methods require a kernel that
supports keyed appends; older kernels reject the calls rather than appending without the keys.

### Scheduled appends

`schedule_append` makes Chronicle append an event when it is due. Chronicle stores the intent durably and appends the
event itself, so you write no timer, poller or cron job, and nothing is lost when your application restarts or runs on
several instances. A schedule is stored intent, not a future event: nothing takes a sequence number or reaches an
observer until the event is due.

```python
from datetime import datetime, timedelta, timezone

from cratis_chronicle import ScheduledAppendsNotSupportedError

ends_at = datetime.now(timezone.utc) + timedelta(days=14)
try:
    result = await store.event_log.schedule_append(
        "trial:vessel-1", ends_at, vessel_id, TrialEnded(ends_at.isoformat())
    )
except ScheduledAppendsNotSupportedError:
    ...  # An older kernel; nothing was sent.
else:
    if not result.is_scheduled:
        print(result.status, result.errors)
```

The key names the intent and is unique in the event sequence; choose it from the business meaning. Scheduling a pending key
replaces it (the revision increases), scheduling the same content again returns `ALREADY_SCHEDULED` and changes nothing, and a key
whose earlier schedule was delivered, cancelled or failed starts a new revision. A key that is being delivered returns
`DELIVERING`; try again afterwards. A rejected event (an unregistered type, content that does not satisfy its schema, or personal
or protected data, which Chronicle would hold unprotected until it is due) is reported as `REJECTED` with its `errors`.

```python
result = await store.event_log.cancel_scheduled_append("trial:vessel-1")
result.is_cancelled  # True when the event is guaranteed never to be appended by this schedule

schedule = await store.event_log.get_scheduled_append("trial:vessel-1")  # None when there is none
failed = await store.event_log.get_scheduled_appends(state=ScheduledAppendState.FAILED)
```

A cancel and the delivery cannot both win; a schedule that is being delivered or was delivered is not cancelled, and the result
says which. When the event is due Chronicle appends it once, as the identity that scheduled it, however delivery repeats; a delivered
schedule carries the sequence number the event got. A refused delivery is retried with a growing delay and then stops as
`FAILED` with its last error; scheduling the key again retries it. Every call raises `ScheduledAppendsNotSupportedError`, sending
nothing, against a kernel that does not advertise the `scheduled-appends` capability.

#### Scheduling together with an append

A command that records a fact and the moment it ends makes two changes that belong together. As two calls they fail apart:
schedule first and a refused append leaves a schedule for a trial that never started, append first and a crash leaves a trial
that never ends. `append_many_with_schedules` sends both in one append and Chronicle commits them in one transaction: the events
and the schedules exist together or not at all.

```python
from cratis_chronicle import ScheduledEvent

result = await store.event_log.append_many_with_schedules(
    vessel_id,
    [TrialGranted(days=14)],
    # The key comes from the business meaning. Granting again replaces the pending end.
    [ScheduledEvent("trial:vessel-1", ends_at, vessel_id, TrialEnded(ends_at.isoformat()))],
)
result.raise_if_failed()
```

`result.schedules` has one `ScheduleResult` per schedule, in order. A refused event (a constraint, a concurrency check), a refused
schedule (an invalid key, an unregistered type, personal or protected data) or a key that is being delivered right now makes the
whole append fail with nothing appended or scheduled: `result.errors` starts with `SchedulesRefused` or `SchedulesDelivering`
(retry the latter). A key can appear once in an append, and the append needs at least one event. It raises
`ScheduledAppendsNotSupportedError`, sending nothing, against a kernel that does not also advertise `append-with-schedules`; it
never falls back to two calls.

### Optimistic concurrency

```python
from cratis_chronicle import ConcurrencyScope

tail = await store.event_log.get_tail_sequence_number(event_source_id=book_id)
# ... decide based on what you read ...
result = await store.event_log.append(book_id, BookBorrowed("ada"), concurrency_scope=ConcurrencyScope(tail))
```

The append is refused when another event was appended for the event source after `tail`. Narrow the scope with
`event_types`, `event_stream_type` or `event_source_type`, or require that nothing exists yet with
`expects_no_matching_event=True`.

### Correlation, causation and identity

Each is carried in a `contextvars.ContextVar`, so it follows `async` code:

```python
from cratis_chronicle import Identity, correlation, identity

with correlation(request_id), identity(Identity(subject=user_id, name=user_name)):
    await store.event_log.append(book_id, BookBorrowed(user_name))
```

## Reducers

A reducer folds the events of one event source into a read model. Return the new state, or `None` to remove it:

```python
import dataclasses

from cratis_chronicle import reducer


@dataclass
class BookLoans:
    title: str = ""
    on_loan: bool = False


@reducer(BookLoans)
class BookLoansReducer:
    def added(self, event: BookAdded, current: BookLoans | None) -> BookLoans:
        return BookLoans(title=event.title)

    def borrowed(self, event: BookBorrowed, current: BookLoans | None) -> BookLoans | None:
        return dataclasses.replace(current, on_loan=True) if current else None
```

Methods can be `async`, and can take an `EventContext` as their last parameter. Read the result with
`await store.read_models.get_instance_by_key(BookLoans, str(book_id))`.

### Passive read models

To build `BookLoans` only when it is requested, add `@read_model(passive=True)` above `@dataclass` on the model.
Import `read_model` from `cratis_chronicle` and keep `@reducer(BookLoans)` on the reducer. The reducer stops receiving
background events and Chronicle does not store the model. Each `get_instance_by_key` call fetches the events for that
key from the reducer's event sequence and runs the reducer in Python. The result is `None` if no state remains.

Register the reducer before reading the passive model. Listing instances, requesting snapshots, observing collections,
or watching changes raises `InvalidArtifactError`, as does registering a projection for a passive model. Passive reducers
do not support pinned event generations. Use `@reducer(BookLoans, active=False)` without a passive model to disable
background delivery without enabling on-demand reads.

### Read model collections and snapshots

Use `get_all_instances(BookLoans)` to retrieve the entire collection. Use `get_instances(BookLoans, skip=0, take=25)`
to read a page from the materialized sink without replaying events. Both return lists of read model objects.

On gRPC `UNAVAILABLE`, the client retries these two reads and non-passive `get_instance_by_key` reads. It makes
at most five attempts, budgets ten seconds in total for retry waits, and returns the last error if it cannot
retry again. A valid `retry-after` trailer sets the minimum wait; if that wait does not fit, the client
returns the error without retrying. A server that cannot be reached also gives `UNAVAILABLE`, so such a read can
wait up to about ten seconds before it fails. The wait budget does not set a deadline on the read itself. Other
gRPC statuses, snapshots, and passive reads are not retried.

For a projection-backed model such as `Book` from [Projections](#projections), pass `event_count` to
`get_all_instances` to rebuild the collection from the first events in the sequence. To see how one instance
changed over time, use `get_snapshots_by_key`:

```python
initial_books = await store.read_models.get_all_instances(Book, event_count=10)
for snapshot in await store.read_models.get_snapshots_by_key(Book, str(book_id)):
    print(snapshot.instance, snapshot.occurred, snapshot.correlation_id)
```

Snapshots are returned oldest first, grouped by correlation ID. Each contains the model state after its group
and the `AppendedEvent` objects in `snapshot.events`. Replay and snapshot queries use the event log by default;
pass `event_sequence_id` to select another sequence. Snapshot retrieval requires a projection because the kernel
cannot replay client-side reducers.

### Observe a read model collection

Use `observe(BookLoans)` to receive the current materialized collection and a new list each time the kernel
reports an update. Pass `filter` to select instances locally, or `occurrence` to observe an existing named
occurrence instead of the default one.

```python
async with store.read_models.observe(BookLoans, filter=lambda book: book.on_loan) as collections:
    async for books in collections:
        print(books)
```

### Watch individual read model changes

Use `watch(BookLoans)` to receive live additions, modifications, and removals. Entering the context waits until
Chronicle confirms the subscription, so events you append inside the context can be observed. A watch does not
send an initial collection or replay earlier changes.

```python
async with store.read_models.watch(BookLoans) as changes:
    async for change in changes:
        print(change.model_key, change.change_type, change.instance, change.event_sequence_number)
```

A changeset also carries the namespace, occurrence time, and correlation ID when available. This watch uses
kernel notifications from projections and active reducers. A removal from a locally registered reducer has no
model instance. Watches use the registered reducer's event sequence, or the event log otherwise; pass
`event_sequence_id` to select a different sequence. The watch RPC does not select an occurrence; use `observe`
for that.

Exiting either context or stopping the event store cancels the stream. If the connection drops, open a new
context to resume listening. A watch does not recover changes missed while disconnected.

### Pinned generation delivery for reducers

If a reducer's handlers were written against an older event generation, use
`@reducer(BookLoans, generation_delivery=EventGenerationDelivery.PINNED)`. Import `EventGenerationDelivery` from
`cratis_chronicle`. The kernel delivers content in the generation declared by each handler's event type. Leave the
option unset to keep the default, `EventGenerationDelivery.COMPATIBILITY`, and preserve the existing behavior.

## Projections

A projection declares how events map onto a read model; the kernel runs it, so it keeps working while your process
is down:

```python
from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class Book:
    title: str = ""
    author: str = ""
    times_borrowed: int = 0
    last_borrower: str = ""


@projection(Book)
class BookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(BookAdded).set("title").set("author")
        builder.from_(BookBorrowed).increment("times_borrowed").set("last_borrower", from_="borrower")
```

Same-named properties are mapped automatically unless `builder.no_auto_map()` is called. The builder also supports
`set_value`, `set(..., from_context="occurred")`, `add`, `subtract`, `decrement`, `count`, `join` for events of other
event sources, and `children` for collections.

### Model-bound projections

The read model class can describe its projection itself. Class decorators name the events it is built from or removed
with, and markers in `typing.Annotated` say how a field gets its value:

```python
from datetime import datetime
from typing import Annotated

from cratis_chronicle import from_event, increment, removed_with, set_from, set_from_context


@from_event(BookAdded)
@removed_with(BookRemoved)
@dataclass
class Book:
    title: str = ""
    author: str = ""
    added: Annotated[datetime | None, set_from_context(BookAdded, "occurred")] = None
    times_borrowed: Annotated[int, increment(BookBorrowed)] = 0
    last_borrower: Annotated[str, set_from(BookBorrowed, "borrower")] = ""
```

The kernel receives the same definition as from the equivalent declarative projection, with the read model id as the
projection id. Same-named properties are mapped automatically unless the class is decorated with `@no_auto_map`;
`not_projected` keeps a field out of auto-mapping. The field markers are `set_from`, `set_from_context`,
`set_from_event_source_id`, `set_value`, `add_from`, `subtract_from`, `increment`, `decrement`, `count`, `join` and
`children_from` (with `removed_with` on the same field to remove a child). Every class decorator registers the read
model as a projection; a read model with field markers only needs `@model_bound`, which also sets the projection id and
event sequence. `@not_rewindable` stops replays.

## Reactors

A reactor runs side effects as events are appended:

```python
from cratis_chronicle import EventContext, reactor, tag


@tag("loans", "notifications")
@reactor
class LoanNotifications:
    async def borrowed(self, event: BookBorrowed, context: EventContext) -> None:
        await send_mail(f"{context.event_source_id} was borrowed by {event.borrower}")
```

A method that raises fails only its event source's partition; the kernel retries it later while other event sources
keep flowing.

Here `@tag` labels the reactor definition; it doesn't filter which events the reactor receives. You can also tag a
reducer or declarative projection class to label its definition.

### Pinned generation delivery for reactors

If a reactor still expects an older event generation, use `@reactor(generation_delivery=EventGenerationDelivery.PINNED)`.
Import `EventGenerationDelivery` from `cratis_chronicle`. The kernel delivers content in the generation declared by
the handler's event type, and `context.event_type.generation` reports that generation. Leave the option unset to keep
`EventGenerationDelivery.COMPATIBILITY` and preserve the existing delivery behavior.

`context.appended_generation` reports the original generation, which can differ from the delivered generation. It is
`None` when the kernel did not record it or when the service does not report it, as with event-log reads.

## Observer operations

Use `store.observers` to inspect a reactor, reducer, or projection in the current namespace. Pass the id used at
registration, such as `LoanNotifications` for the reactor above. The kernel looks up its event sequence unless you
pass `event_sequence_id` explicitly.

```python
state = await store.observers.get_state("LoanNotifications")
print(state.running_state.name, state.last_handled_event_sequence_number)

for failure in await store.observers.get_failed_partitions("LoanNotifications"):
    print(failure.partition, failure.is_resolved)
```

After fixing a handler, use `retry_partition(observer_id, partition)` to retry a failed partition. This does not
clear quarantine. Use `replay(observer_id)` or `replay_partition(observer_id, partition)` to reprocess earlier events.
A replay can repeat reactor side effects. `replay` returns a job id if the kernel accepts the replay, not a
completion signal. `fast_forward(observer_id)` skips pending events and discards outstanding partition failures
rather than retrying them. An `ACCEPTED` retry or fast-forward outcome means the kernel queued the operation,
not that it finished.

## Behavior patterns

Use `store.patterns.patterns_at(scope)` to discover which actions a scope, usually a user, typically takes at the
current moment. Use `get_patterns(scope, facets)` when you already know the action and want to match established
patterns: it only returns patterns whose facets are all in the query, including the command type if the pattern
names one. Both return `BehaviorPattern` values or an empty list when nothing matches above the server threshold.

```python
from cratis_chronicle import FacetName, FacetSet

patterns = await store.patterns.patterns_at("clerk-42")
invoice_patterns = await store.patterns.patterns_at(
    "clerk-42", also_constraining=FacetSet().with_(FacetName.AGGREGATE_TYPE, "Invoice")
)
```

To ask about another time, pass `moment` as a `datetime`. It defaults to now in the application's local timezone.
An explicit moment uses its own offset without converting to UTC; a naive value is treated as UTC. The derived
`Day` and `TimeBucket` replace any supplied values for those facets. Use `to_time_bucket(moment)` from
`cratis_chronicle` when you need the same time bucket in application code.

## Constraints

```python
from cratis_chronicle import ConstraintBuilder, constraint


@constraint
class UniqueIsbn:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("unique-isbn").on(BookAdded, "isbn")
```

## Instances and dependency injection

Reactors, reducers, projections and constraints are created with no arguments. Pass
`Artifacts.discover(..., instance_factory=container.resolve)` to create them from your own container.

## Next

- [Feature coverage](feature-coverage.md) lists what the client covers compared with the .NET client.
- [`Samples/library`](https://github.com/Cratis/Chronicle.Python/blob/main/Samples/library/main.py) runs every feature above against a local kernel.
