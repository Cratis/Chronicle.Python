---
title: Python client
description: Use Chronicle from Python with the async-first cratis-chronicle package — installation, connection, and Python-specific APIs.
---

`cratis-chronicle` lets an `asyncio` application append events to Chronicle, build read models from them, and react
to them, using decorated dataclasses and classes instead of hand-written gRPC calls. It builds on the generated
`cratis-chronicle-contracts` package from the [Chronicle repository](https://github.com/Cratis/Chronicle/tree/main/Source/Clients/Python).

The client is not published to PyPI. Add it as a dependency
straight from GitHub:

```toml
[project]
dependencies = [
    "cratis-chronicle @ git+https://github.com/Cratis/Chronicle.Python@main",
]
```

This section covers what is specific to Python. Chronicle concepts and workflows are explained once in the shared
Chronicle docs, which show Python examples in their Python tabs. A Python tab that says the client does not support a
workflow yet marks a gap listed in [Feature coverage](./feature-coverage.md).

## Start here

[Get started with the Python client](./getting-started.md) installs the client, starts a local development kernel,
and walks through events, appends, reducers, projections, reactors and constraints.

## Shared Chronicle topics

- [Get started](/chronicle/get-started/)
- [Events and event logs](/chronicle/events/)
- [Appending events](/chronicle/events/appending/)
- [Read models](/chronicle/read-models/)
- [Projections](/chronicle/projections/)
- [Reactors](/chronicle/reactors/)
- [Reducers](/chronicle/reducers/)
- [Constraints](/chronicle/constraints/)

## Python-specific pages

- [Connection strings](./connection-strings.md) — the `chronicle://` grammar, credentials and TLS options
- [Rehearsals and branches](./rehearsals-and-branches.md) — work in a rehearsal or branch and tell which one an event came from
- [OpenTelemetry](./telemetry.md) — trace client operations, collect metrics and propagate context over gRPC
- [Feature coverage](./feature-coverage.md) — what the client covers compared with the .NET client
- [Building the Python client](./client-development-guide.md) — architecture, wire conventions and local development
