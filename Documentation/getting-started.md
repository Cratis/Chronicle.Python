# Getting started

If you need to append, read, or subscribe to events in an application today, choose one of the other
Cratis Chronicle clients listed below. Chronicle.Python is a scaffold: its parser can tell you which endpoint a
connection string describes, but the package cannot connect to it. The
[initial authenticated append milestone](https://github.com/Cratis/Chronicle.Python/issues/4) tracks the first append.

## What works today

| You want to… | Status |
| --- | --- |
| `pip install cratis-chronicle` from PyPI | Not possible. No package is published |
| Connect to Chronicle and append events from Python | Not possible through this package yet. It exposes `__version__` and a connection-string parser that opens no connection |
| Parse a `chronicle://` connection string | Supported. See [Connection strings](connection-strings.md) |
| Build the client from source and run its checks | Supported. See [Development setup](../README.md#development-setup) |
| Use Chronicle from another language now | Use the [.NET](https://github.com/Cratis/Chronicle), [TypeScript](https://github.com/Cratis/Chronicle.TypeScript), [Kotlin/Java](https://github.com/Cratis/Chronicle.Kotlin), or [Elixir](https://github.com/Cratis/Chronicle.Elixir) client |

## Contribute

To work on the Python client, follow [Building the Chronicle Python client](client-development-guide.md).
Its probe uses the generated contracts directly to check authentication and gRPC against a local kernel.
It is a contributor diagnostic, not an application example. See the [contribution guide](../CONTRIBUTING.md)
for the checks to run before submitting a change.
