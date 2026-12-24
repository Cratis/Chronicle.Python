---
title: Building the Python client
description: How the Python client is layered on the generated contracts, its wire conventions, and how to develop and test it against a local kernel.
---

This guide is for contributors to the client. For using it, start with [Getting started](getting-started.md).

## Set up from source

With Python 3.10 or newer and Git, follow the [development setup](https://github.com/Cratis/Chronicle.Python#development-setup). You also need
Docker to run the local kernel the integration tests use.

## Architecture boundary

Chronicle exposes gRPC services generated from code-first contracts in the core
[`Cratis/Chronicle`](https://github.com/Cratis/Chronicle) repository:

```text
Chronicle C# contracts
  -> generated .proto files (Source/Kernel/Protobuf)
    -> generated Python contracts package (Source/Clients/Python, cratis-chronicle-contracts)
      -> idiomatic Chronicle.Python API (this repository)
```

The contracts package is a dependency of this one. Generated messages and stubs must not be copied, edited or
recreated by hand here; a wrong or missing contract is fixed in the Chronicle repository.

### Contracts distribution

`cratis-chronicle-contracts` is not published to PyPI. `pyproject.toml` installs it straight from the Chronicle
repository:

```text
cratis-chronicle-contracts @ git+https://github.com/Cratis/Chronicle@v19.273.0#subdirectory=Source/Clients/Python
```

The generated modules are not committed in Chronicle; the package's build hook (`hatch_build.py`) runs its
`generate.py` over the committed `.proto` files while pip builds it. The install therefore needs Git and network
access to GitHub. The dependency is pinned to a released Chronicle tag, so every install builds the same contracts.
Move the tag forward in its own change when the client needs contracts from a newer kernel release.

To work against a local Chronicle checkout instead, install it over the dependency:

```shell
python -m pip install -e ../Chronicle/Source/Clients/Python
```

## Local kernel

```shell
docker run --rm -p 127.0.0.1:35000:35000 cratis/chronicle:latest-development
```

The development kernel listens on port `35000` with TLS and a self-signed certificate, serves gRPC, the OAuth token
endpoint and the Workbench on that one port, and accepts the development client credentials. Its data is lost when
the container stops. Name the exact image in any issue or pull request that exercises network behavior.

Run every test, including the integration tests, against it:

```shell
CHRONICLE_CONNECTION_STRING=chronicle://localhost:35000 pytest
```

## Module map

| Module | Responsibility |
| --- | --- |
| `connection_string` | Parsing `chronicle://` connection strings |
| `auth` | OAuth client-credentials tokens, refresh, and the gRPC metadata plugin that attaches them |
| `connection` | The TLS channel, generated stub access, and the keep-alive session with reconnect |
| `client`, `event_store` | The public entry points |
| `events`, `event_types` | `@event_type`, event metadata, and event type registration |
| `event_sequences` | Append and read, results, concurrency scopes |
| `observation`, `reactors`, `reducers` | Handler discovery and the bidirectional observation streams |
| `projections`, `read_models`, `constraints` | Declarations the kernel runs, and reading read models back |
| `serialization`, `schemas`, `concepts`, `_wire` | Wire-value conversion and JSON schemas |
| `correlation` | Correlation id, causation and identity in context variables |
| `artifacts` | Discovering and sorting decorated classes |

Generated stubs are reached only through `ChronicleConnection.stub(...)`, and generated messages never appear in the
public API.

## Wire conventions

The core Chronicle repository owns the value contract; the other clients are evidence, not authority.

- JSON property names are camelCase, as the .NET client writes them.
- UUIDs travel as canonical strings in JSON, and as `bcl.Guid` (the .NET mixed-endian layout, which is
  `uuid.UUID.bytes_le`) in contracts.
- Datetimes travel as ISO 8601; the kernel writes up to seven fractional digits.
- Durations use the .NET `TimeSpan` form, `[-][d.]hh:mm:ss[.fffffff]`.
- Concepts travel as the value they wrap, and their schemas describe that value.
- A sequence number of `2**64 - 1` means "unavailable"; sent as a concurrency scope's sequence number it disables the
  check.
- Event type id filters are one comma-joined string, not a repeated field.

## Adding a field to a registered event generation

From Chronicle 19.268.0, a text, list or object field added to a registered generation must be
nullable or have a default. Numbers and booleans do not need a default. The kernel records the
default for a field added in place and fills it in when reading older events. Use a constant: the
kernel refuses changes to a recorded default. Use a new generation to change it.
An object default also changes if its class gains a field with a default, and the kernel then refuses it.
Use Chronicle 19.270.0 or later when registering a fractional default such as `0.1` more than once.
Keep a `Decimal` default within the precision of a double (15 significant digits). A kernel that stores its data in
MongoDB keeps the default as a double, so it refuses a longer one the next time the application registers it.

The Python client sends dataclass field defaults, separately from the schema, only when the application asks for it
with `ChronicleClient(..., propose_declared_defaults=True)`. Without the setting nothing is sent: a text, list or
object field with a default is refused when added in place, and a default the kernel has already recorded stays as
it is. With the setting, a different default for such a field makes the registration fail. The client omits
`None` and only runs `default_factory` for `list`, `dict`, `set`, `frozenset` and `tuple`, which produce empty containers.
Other factories may produce different values each time and are not used for registration.
A default that has no JSON form, such as `nan` or an arbitrary Python object, is not sent either.
The kernel [does not apply these proposals on first registration][first-registration];
it [applies them to additions to a stored generation][added-default].

[first-registration]: https://github.com/Cratis/Chronicle/blob/v19.273.0/Source/Kernel/Core/EventTypes/EventTypeRegistrationSchema.cs#L23-L28
[added-default]: https://github.com/Cratis/Chronicle/blob/v19.273.0/Source/Kernel/Core/EventTypes/EventTypeRegistrationSchema.cs#L39-L48

## Observation protocol

Reactors and reducers open a bidirectional `Observe` stream. The first message registers the observer under the
current connection id; the kernel then sends deliveries, each answered with a result carrying its `DeliveryId`.
The client asks for page delivery, so a delivery can carry several partitions; a kernel that does not page sends one
partition in the message's own fields, and both shapes are handled. The kernel drops subscriptions when it evicts a
connection, so `observation.keep_observing` re-registers under every new connection id.

## Documentation snippets

The shared Chronicle documentation shows a Python tab next to every client example. Its code lives here, in
`Documentation/client-snippets/<id>.md`, one file per snippet id the shared pages reference. A file holds one
`python` block, or a `text` block saying the client does not support the workflow yet or that it does not apply to
Python. When a feature lands, replace its "does not support" notes with code.

```shell
python Documentation/validate-client-snippets.py
```

The validator compiles every block, checks every `cratis_chronicle` import, and type-checks calls into the client
with mypy. The `Client Snippet Verification` workflow runs it on every change to the snippets or the source, and
merges to `main` trigger a documentation site build.

## Definition of done

- Unit tests cover the decisions and failures the change makes; an integration test covers new kernel behavior.
- `ruff format --check .`, `ruff check .`, `mypy src` and `pytest` pass, with and without a kernel.
- Documentation names unsupported behavior; [Feature coverage](feature-coverage.md) and the affected snippets are updated.

## Building blocks for observation and registration

These modules need a kernel that serves the multiplexed observation, registration status, and keep-alive status
contracts (not yet released). They are not yet wired into a connection or client class; that comes with the
connection work.

| Module | Purpose |
| --- | --- |
| `cratis_chronicle.multiplexed_observation` | `MultiplexedObservationChannel` shares one bidirectional call between all reactors and reducers of a connection. `use_multiplexed_observation(capabilities, enabled=True)` decides whether to use it: only when the kernel advertises `multiplexed-observation` and the option is on; otherwise keep one `Reactors.Observe` or `Reducers.Observe` stream per observer |
| `cratis_chronicle.projection_registration` | `register_projections` sends a registrant (the program name by default), polls `GetRegistrationStatus` until the kernel applied the registration, raises `ProjectionRegistrationNotApplied` on failure, ignores `UNIMPLEMENTED`, and honors a `retry-after` trailer on `UNAVAILABLE` |
| `cratis_chronicle.kernel_status` | `KernelStatusMonitor` logs when a keep-alive reports the kernel as degraded or recovering, and when it accepts calls normally again |

## Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| `pip install -e ".[dev]"` fails cloning Chronicle | The install cannot reach `github.com`, or Git is not on the `PATH` |
| `ModuleNotFoundError: cratis_chronicle_contracts.sequences_pb2` | The contracts were built without their generated modules. Reinstall them; a local checkout needs `python generate.py --proto-root ../../Kernel/Protobuf` first |
| `docker run` fails with `port is already allocated` | Another process uses port 35000. Publish another host port (`-p 127.0.0.1:35100:35000`) and use it in the connection string |
| `ChronicleConnectionError` right after `docker run` | The kernel is still starting. Retry once the token endpoint answers |
| gRPC `UNAVAILABLE` with `CERTIFICATE_VERIFY_FAILED` | `skipTlsValidation=false` with a kernel whose certificate is not trusted. Pass `root_certificates` to the client |
