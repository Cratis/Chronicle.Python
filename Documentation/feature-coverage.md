---
title: Feature coverage
description: Which Chronicle features the Python client covers compared with the .NET client, where it differs, and the limitations to know before you depend on it.
---

The .NET client is the reference for what a Chronicle client offers. This page maps its feature areas to this
client. "Covered" means implemented and exercised by the integration tests against a development kernel; it is not
a claim of behavioral equivalence with every option of the .NET API.

| Area | .NET client | Python client |
| --- | --- | --- |
| Connection string (`chronicle://`) | Full grammar, SRV, multiple hosts, API keys, `auth=none` | Single host, client credentials, `skipTlsValidation` |
| OAuth client credentials, proactive refresh | Yes | Covered |
| TLS | Validation off by default, custom certificates | Trusts a local kernel's presented certificate when `skipTlsValidation=true`; remote kernels always verified; `root_certificates` for a CA |
| Keep-alive session and reconnect | Yes | Covered: answers keep-alives, watchdog, jittered backoff, observers re-register per connection |
| Compatibility pre-flight | Yes | [Checks wire compatibility](getting-started.md#kernel-compatibility) before connecting, with a legacy schema fallback and an explicit opt-out |
| Event stores and namespaces | Yes | Covered (`get_event_store(name, namespace)`) |
| Event types with generations and JSON schemas | Yes, with migrations | Covered: `@event_type_migration` registers upcasts and downcasts between adjacent generations. Dataclass defaults are sent only with `propose_declared_defaults=True`; the kernel uses them for fields added in place |
| Append, append many | Yes | Covered |
| Append once, static tags, named tags, event source definitions | Yes | Append once covered (`append_once`, `append_many_once`). [`@tag`](getting-started.md#static-event-tags) covers static tags on events, reactors, reducers, and declarative projections. [Named tags](getting-started.md#named-event-tags) on all four append methods and in the read event context. [Event source and stream definitions](event-sources.md) support registration, append routing, concurrency dimensions, and source metadata on event contexts |
| Scheduled appends | Yes | Covered (`schedule_append`, `cancel_scheduled_append`, `get_scheduled_append`, `get_scheduled_appends`, and `append_many_with_schedules` to commit schedules with an append); needs Chronicle 19.244.0 or later, and 19.245.0 for `append_many_with_schedules`. [Scheduled appends](getting-started.md#scheduled-appends) |
| Optimistic concurrency scopes | Yes | Covered |
| Unique and unique-event-type constraints | Yes | Covered |
| Read the event log | Yes | Covered: by event source, from a sequence number, tail, has-events |
| Correlation, causation, identity | Yes | Covered, through `contextvars` |
| Reactors | Yes, with middlewares | Covered |
| Reducers | Yes, active and passive | Active reducers and [passive reducer reads by key](getting-started.md#passive-read-models) covered |
| Pinned generation delivery and appended generation | Yes | Reactors and reducers can opt in to pinned delivery; their event contexts report the original generation when known |
| Declarative projections (`IProjectionFor<T>`) | Yes | Covered: from, join, children, removed-with, auto-map, counters, context values |
| Model-bound projections (attributes on read models) | Yes | [Covered](getting-started.md#model-bound-projections): from-event, set-from (event, context, event source id, value), add, subtract, increment, decrement, count, join, children, removed-with, no-auto-map, not-projected, not-rewindable, event sequence. Not yet: set-once, constant keys, nested objects, clear-with, from-every/from-all, removed-with-join, variants, composite keys, children ordering |
| Read model instance retrieval | Yes | Covered: by key, all instances, and paged materialized instances |
| Read model snapshots | Yes | Projection snapshots by key, grouped by correlation ID; bounded collection replay by event count |
| Read model change watching, occurrences | Yes | [Observe materialized collections](getting-started.md#observe-a-read-model-collection) (optionally by named occurrence) or [watch individual changesets](getting-started.md#watch-individual-read-model-changes); occurrence management not covered |
| Concepts (`ConceptAs<T>`) | Yes | Covered (`@concept`) |
| Compliance (PII) and encryption | Yes | Not yet |
| Aggregates / unit of work / transactions | Yes | Not yet |
| Captures | Management by CDL text | Covered: [Captures](captures.md). `@capture` classes are registered on connect, and `event_store.captures` validates, registers, starts, stops, deletes and lists captures and reads what they appended. The engine runs `api` and `events` sources with root-level `append` rules |
| External services (HTTP, gRPC, database) | Yes | Registration covered, gRPC included: [External services](external-services.md). Write operations and [external service sinks](external-service-sinks.md) for read models and reducers covered, with per-operation idempotency (`idempotent()`, `not_idempotent()`, required for gRPC writes) an optional, derived replay policy, stored secrets in operation headers and values, and managed identity authorization; they need the contracts of a kernel with external service sinks |
| Secrets (write-only store) | `eventStore.Secrets` | Covered: `event_store.secrets.set`, `remove`, `list` with `SecretScope` global, event store and namespace. See [Stored secrets](external-services.md#stored-secrets) |
| Rehearsals and branches | Yes | Covered: rehearsal registration and merge, branch start, renew, discard and merge, working in a rehearsal's or branch's event store, reactors opted in per branch name, and the rehearsal and branch on the event context. See [Rehearsals and branches](rehearsals-and-branches.md) |
| Event seeding, jobs, webhooks, event store subscriptions | Yes | Not yet |
| Observers management (replay, failed partitions) | Yes | [Observer operations](getting-started.md#observer-operations): state, replay, partition replay, failed partition history and retry, fast-forward |
| Telemetry (OpenTelemetry) | Yes | Not yet |
| Framework integration | ASP.NET Core | None; plain `asyncio` |

## Known limitations

- The client depends on generated contracts installed from the Chronicle repository's `main` branch, so it follows
  the newest kernel. Pin a commit in `pyproject.toml` to stay on one.
- gRPC cannot turn certificate validation off. With `skipTlsValidation=true` (the default, like the .NET client) the
  client trusts the certificate a `localhost` or loopback kernel presents when it connects, and the certificate must
  name the host in the connection string. For any other host the option is ignored: the certificate must chain to a
  trusted root or to `root_certificates`. See [Authentication and TLS](authentication-and-tls.md).
