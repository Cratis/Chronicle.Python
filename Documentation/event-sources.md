---
title: Event source and stream definitions
description: Register event sources and streams in the Python client and route appends through them with optimistic concurrency.
---

An event source definition names a source and its streams. Register the definition with the event store, then choose it when appending. Routing belongs to the append, not to the event type. All four append methods support both definition routing and [named tags](getting-started.md#named-event-tags) in the same call.

## Define and register an event source

Use `@event_source` to declare a source. By default, `AccountEventSource` is registered as `Account`; pass `name=` to choose a different name. You can also pass an `EventSourceDefinition` directly in `Artifacts.of`.

```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, ConcurrencyDimensions, EventStreamDefinition, event_source, event_type


@event_source(
    description="Bank account",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition(
            "Transactions",
            "Money movements",
            ConcurrencyDimensions.EVENT_SOURCE_ID | ConcurrencyDimensions.EVENT_STREAM_ID,
        ),
    ),
)
class AccountEventSource:
    pass


@event_type
@dataclass
class MoneyDeposited:
    amount: int


artifacts = Artifacts.of([AccountEventSource, MoneyDeposited])
await store.register(artifacts)
```

You can also pass `artifacts` to `ChronicleClient` to register at startup. Registering a name again replaces its definition. Removing a definition from code does not delete it from the kernel.

## Append to a stream

Pass the decorated class, an `EventSourceDefinition`, or the registered name as `event_source`. The definition name determines `EventSourceType`, and the stream name determines `EventStreamType`. Use `event_stream_id` to identify a particular stream instance.

```python
result = await store.event_log.append(
    "account-42",
    MoneyDeposited(100),
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id="2025",
)
result.raise_if_failed()
```

The same routing arguments work with `append_once`. After reading or observing a routed event, `event.context.event_source` contains `"Account"` on a read, or `context.event_source` in a reactor or reducer. An append without a definition keeps its existing routing and has `event_source` set to `None` in the context.

## Route events within a batch

Use `Routed` to override the call-level defaults for individual events. `append_many` sends the entire batch as one append; each event keeps its own source and stream. You can also pass a non-default `event_stream_id` without an event source definition. When an event selects a different source, it does not inherit the call-level stream name. With `append_many_once`, use `(Routed(event, ...), idempotency_key)` pairs for events that need overrides.

```python
from cratis_chronicle import EventSourceDefinition, Routed

await store.event_sources.register(EventSourceDefinition("Audit"))
batch = await store.event_log.append_many(
    "account-42",
    [MoneyDeposited(50), Routed(MoneyDeposited(25), event_source="Audit")],
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id="2025",
)
batch.raise_if_failed()
```

## Choose the concurrency scope

An explicit `concurrency_scope` takes precedence. Otherwise, nonempty stream dimensions take precedence over source dimensions. The client reads the tail using only the selected dimensions and checks for matching events appended since that tail. When selected, an unspecified stream type or ID uses `All` or `Default`, respectively. If there is no matching event yet, the first append is not checked. When neither definition specifies dimensions, the client does not add a concurrency check.

`append_many_once` raises `ValueError` before reading a tail or appending if its routes require distinct scopes for the same event source ID. Pass a single explicit `concurrency_scope` if you need to append those routes in one keyed batch.

## Routing errors

These errors are raised before the client sends the append:

| Error | Cause |
| --- | --- |
| `InvalidEventSourceDefinitionError` | A name is empty, a source name is repeated in one registration, or a stream name is repeated within a source. |
| `UnknownEventSourceError` | The source is not registered with this event store. |
| `UnknownEventStreamError` | The stream is not defined on the selected source. |
| `ConflictingEventSourceRoutingError` | A stream name was given without a source definition, or an explicit source or stream type contradicts the definition route. The legacy defaults `Default` and `All` do not contradict a route. |
