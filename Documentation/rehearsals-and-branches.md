---
title: Rehearsals and branches
description: Work in a Chronicle rehearsal or branch from Python - register rehearsals, start, renew, merge and discard branches, append in them and read which one an event came from.
---

A rehearsal is a stage inside the production deployment with its own events, and a branch is a temporary copy of
main or of a rehearsal, held by a lease. See [Rehearsals](/chronicle/rehearsals/) for what each is and how the kernel
keeps them apart. In Python, both are reached through `event_store.branches`.

## Rehearsals

Register each rehearsal the application declares, with its merge setting. Merging is off unless you opt in:

```python
await event_store.branches.register_rehearsal("Staging", allow_merge=True)
```

`for_rehearsal` returns the event store as seen from within the rehearsal. Appends go to the rehearsal, and read
models read the rehearsal's own read models over production's:

```python
staging = await event_store.branches.for_rehearsal("Staging")
await staging.event_log.append(book_id, BookAdded(title="Dune"))
```

A rehearsal name starts with a letter and holds at most 32 letters, digits and dashes; `Production` and `Main` are
reserved. An invalid name raises `InvalidRehearsalNameError` before anything is sent to the kernel.
`merge_rehearsal("Staging")` merges every event, or the sequence numbers you pass, into production and deletes the
rehearsal.

## Branches

A branch needs a lease; there is no default. Start one from the event log, or with `branches.start`, which also takes
`rehearsal=` to branch a rehearsal instead of main:

```python
from datetime import timedelta

from cratis_chronicle import BranchLease

lease = BranchLease(duration=timedelta(hours=4), grace_period=timedelta(days=1))
branch = await event_store.event_log.branch("Simulation", simulation_id, lease, tags=["pricing"])

simulation = await branch.get_event_store()
await simulation.event_log.append(product_id, PriceChanged(price))
```

The returned `Branch` describes the branch when you got it: its origin, fork point, tags, lease and `BranchStatus`.
`renew()`, `discard()` and `merge(events)` each return a fresh `Branch`. Get one back later with
`branches.get(name, id)`, or list the open branches with a name with `branches.get_open(name)`. A lease without a
positive duration and grace period raises `InvalidBranchLeaseError`.

## Reactors

Reactors run in rehearsals as they run in production. In a branch, only reactors opted in for the branch name run:

```python
from cratis_chronicle import reactor, runs_in_branch


@runs_in_branch("Simulation")
@reactor
class QuoteCalculator:
    async def quote_requested(self, event: QuoteRequested) -> None: ...
```

## The event context

`EventContext.rehearsal` names the rehearsal an event was appended in, and `EventContext.branch` is a
`BranchReference` with the branch's name and id. Both are `None` for an event in production.

Working in a rehearsal or branch needs an event store from `ChronicleClient.get_event_store`; one constructed directly
raises `BranchesNotSupportedError`.
