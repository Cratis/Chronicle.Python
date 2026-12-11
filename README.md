# Chronicle for Python

[![Build](https://github.com/Cratis/Chronicle.Python/actions/workflows/build.yml/badge.svg)](https://github.com/Cratis/Chronicle.Python/actions/workflows/build.yml)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Discord](https://img.shields.io/discord/1182595891576717413?label=Discord&logo=discord&color=7289da)](https://discord.gg/kt4AMpV8WV)

The experimental, async-first Python client for [Cratis Chronicle](https://github.com/Cratis/Chronicle), the
open-source (MIT) event-sourcing database and processing runtime. Describe events as dataclasses, append them, and
let reducers, projections and reactors build read models and side effects from them. The API can change without
notice. It is not on PyPI; add it as a dependency straight from GitHub.

```python
async with ChronicleClient("chronicle://localhost:35000") as client:
    store = await client.get_event_store("library")
    await store.event_log.append(book_id, BookAdded("Dune", "Frank Herbert", isbn))
    loans = await store.read_models.get_instance_by_key(BookLoans, str(book_id))
```

## Add it to your project

You need Python 3.10 or newer and Git. The client is installed from this repository, and pip builds its generated
contracts (`cratis-chronicle-contracts`) from the [Chronicle repository](https://github.com/Cratis/Chronicle/tree/main/Source/Clients/Python),
so the install needs network access to GitHub.

In `pyproject.toml`:

```toml
[project]
dependencies = [
    "cratis-chronicle @ git+https://github.com/Cratis/Chronicle.Python@main",
]
```

In `requirements.txt`:

```text
cratis-chronicle @ git+https://github.com/Cratis/Chronicle.Python@main
```

Or directly:

```shell
python -m pip install "cratis-chronicle @ git+https://github.com/Cratis/Chronicle.Python@main"
```

Replace `main` with a release tag, such as `@v1.0.0`, to pin a version; the
[releases](https://github.com/Cratis/Chronicle.Python/releases) list them. The contracts follow Chronicle's `main`
branch, and so the newest kernel.

Start with [Getting started](Documentation/getting-started.md); [`Samples/library`](Samples/library/main.py) runs
every feature against a local kernel.

## Current status

| Area | Status |
| --- | --- |
| Connect, authenticate (OAuth client credentials), keep-alive and reconnect | Implemented |
| Event types, append, append many, read, concurrency scopes, constraints | Implemented |
| Reducers, declarative projections, reactors, read models by key | Implemented |
| Everything else the .NET client offers | See [Feature coverage](Documentation/feature-coverage.md) |
| `cratis-chronicle` on PyPI | Not published. Add it from GitHub, as in [Add it to your project](#add-it-to-your-project) |
| Generated contracts (`cratis-chronicle-contracts`) | Not on PyPI. Installed from [`Source/Clients/Python`](https://github.com/Cratis/Chronicle/tree/main/Source/Clients/Python) in the Chronicle repository, which generates the gRPC stubs as it builds |
| Python versions | 3.10 or newer; CI runs 3.10, 3.11, 3.12, 3.13, and 3.14 |
| Shared Chronicle documentation (language tabs) | Integrated. Python snippets live in [`Documentation/client-snippets`](Documentation/client-snippets) and are checked by `Documentation/validate-client-snippets.py` |

Questions: ask the Cratis team and other developers on the [Cratis Discord](https://discord.gg/kt4AMpV8WV).

## Development setup

Python 3.10 or newer and Git are required. The install builds the contracts from the Chronicle repository on
`github.com`, so it needs network access to GitHub as well as PyPI.

```shell
git clone https://github.com/Cratis/Chronicle.Python.git
cd Chronicle.Python
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Confirm that the package and its generated contracts import:

```shell
python -c "import cratis_chronicle, cratis_chronicle_contracts; print(cratis_chronicle.__version__)"
```

The command prints a development version derived from Git, such as `0.0.1.dev47+g…`. It prints `0.0.0` when the
package metadata cannot be found, which usually means the editable install did not run in the active environment.

Run the same checks as CI (the full list, with expected results, is in [CONTRIBUTING.md](CONTRIBUTING.md#required-checks)):

```shell
ruff format --check .
ruff check .
mypy src
pytest
python -m build
python -m twine check dist/*
```

## Repository map

| Path | Purpose |
| --- | --- |
| `src/cratis_chronicle/` | Idiomatic Python client package |
| `tests/` | Unit and contract-facing tests |
| `Documentation/` | Python-specific setup and contributor guidance |
| `Samples/` | Runnable examples added as client milestones become available |

The non-idiomatic generated protobuf surface is owned and released from the core Chronicle repository. It should
not be copied or manually mirrored here.

## Tests against a kernel

The integration tests run when `CHRONICLE_CONNECTION_STRING` names a development kernel, and are skipped otherwise:

```shell
docker run -d --rm -p 127.0.0.1:35000:35000 cratis/chronicle:latest-development
CHRONICLE_CONNECTION_STRING=chronicle://localhost:35000 pytest
```

## License

Chronicle.Python is licensed under the [MIT License](LICENSE).
