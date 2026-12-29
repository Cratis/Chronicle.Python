---
title: External service sinks
description: Store a Chronicle read model or reducer in an HTTP or gRPC external service from Python, with read-back, idempotent writes, replay control and echo protection.
---

An external service sink stores a read model, projected or reduced, in an
[external service](external-services.md) instead of in Chronicle. The external service is the storage: nothing is
materialized in Chronicle, and the read model is in the shape the service expects. See
[External service sink](/chronicle/sinks/external-service/) for how the kernel behaves; this page shows the Python
client.

This is not a forwarder. The kernel reads previous state back from the service, so a stateful read model or reducer folds
over what the service holds.

## Declare the sink

Register the service with its [write operations](external-services.md#write-operations), then name it, and the
operations to use, with `@external_service_sink` on the read model class. The same decorator serves a projection's read
model and a reducer's.

```python
from dataclasses import dataclass

from cratis_chronicle import ExternalServiceReplay, external_service_sink, read_model


@external_service_sink(
    "CustomersApi",
    upsert="PutCustomer",
    remove="DeleteCustomer",
    read="GetCustomer",
    replay=ExternalServiceReplay.ALLOWED,
)
@read_model
@dataclass
class Customer:
    name: str = ""
```

| Argument | Meaning |
| --- | --- |
| `service` | The name the external service was registered under. It must allow writes |
| `upsert` | The operation that creates or replaces an instance. Required |
| `read` | The operation that reads an instance back. Required: the previous state always comes from the service |
| `remove` | The operation that removes an instance. Without it, a removal is refused |
| `replay` | `ExternalServiceReplay.ALLOWED` (the default) or `ExternalServiceReplay.DISALLOWED` |

The decorator can sit above or below `@read_model`. It refuses an empty service, upsert or read name with a
`ValueError`. A passive read model has no storage, so registering one with the sink raises `InvalidArtifactError`, as
does naming another sink for the same read model.

Registering the projection or reducer that builds the read model sends the sink along with it; there is nothing more to
call. Register the external service first, because the kernel refuses a sink whose service or operations are unknown, that
names an operation of another role, that has no read operation, or whose read model carries compliance metadata.

## Replay

Replay is part of the sink. With `ALLOWED` a replay re-sends the state with the same idempotency keys as the first time,
so a service that honors them does not apply a write twice. With `DISALLOWED` the observer is not replayable, for
projections and reducers alike, and the kernel refuses a replay request for it:

```python
@external_service_sink(
    "CustomersApi", upsert="PutCustomer", read="GetCustomer", replay=ExternalServiceReplay.DISALLOWED
)
@read_model
@dataclass
class Customer:
    name: str = ""
```

## Several services, in order

A read model can be written to more than one service in a declared order, for a resource that depends on another. Name
the services after the first with `then`. A removal goes the other way, the last service first, so the resource that
depends on another is gone before the one it depends on. Every service needs a `read` operation and can be named once.

```python
@external_service_sink(
    "DirectoryApi",
    upsert="PutUser",
    read="GetUser",
    remove="DeleteUser",
    then=[
        ExternalServiceSinkTarget("GroupsApi", upsert="PutMembership", read="GetMembership", remove="DeleteMembership")
    ],
)
@read_model
@dataclass
class User:
    name: str = ""
```

## What the service receives

Every call carries a stable idempotency key and the correlation id: the HTTP headers `Idempotency-Key` and
`X-Correlation-Id`, or the gRPC metadata `idempotency-key` and `x-correlation-id`. The key is the same for a redelivered or
replayed step. The kernel writes only when the computed state differs from the state it read back, which ends a change
that returns through a capture of the same service. A service that is both captured and written is parked by the
kernel's circuit breaker when the same key keeps echoing.

## Not covered

Listing or observing the instances of such a read model (`get_all_instances`, `get_instances`, observing a collection) is
refused by the kernel, because Chronicle holds none. Bulk or batch writes and ETag concurrency
are not supported.
