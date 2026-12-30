---
title: Captures
description: Declare a Chronicle capture with the capture decorator, or manage captures from Python, so the kernel pulls facts from an external source and appends them as events.
---

Captures turn data that arrives from outside the event log, such as an external API, into events appended to the event
store. A capture is described by a Capture Declaration Language (CDL) document. The kernel parses it, holds it and runs
it, so this client's job is to get declarations to the kernel and report back what it made of them. See the Chronicle
documentation's Capture Declaration Language reference for the full grammar.

## Declaring a capture

Decorate a class with `@capture` and the client saves the capture with the kernel on connect, and starts it, so the
source is live as soon as the application is:

```python
from cratis_chronicle import capture


@capture(
    "5d9c3a54-3e1e-4b8f-a0c8-1f6c2b9d7e10",
    """
    capture InvoiceCapture
      source api
        api InvoicingApi
        route /invoices
        poll 10m
      key id
      append InvoiceStatusChanged
        when status
        status = $.status
    """,
)
class InvoiceCapture: ...
```

The first argument is the GUID the capture is held under. Keep it stable: changing it creates a second capture. Pass
`start=False` to have the capture saved but held, for an environment where the source is not reachable or where starting
it is an operator's decision.

Registration is safe to repeat, and the client repeats it on every connect. A capture the kernel already holds with the
same declaration is left alone, and started if it should run and is not. The kernel refuses to change a started capture,
so one whose declaration changed is stopped, saved and started again. A declaration the kernel rejects is logged with
its line and column, and does not stop the rest of the registration.

## Wrapped lists and paging

This client declares a capture as CDL text, so the response and paging settings of an API source are the `response`,
`paging` and `pages` lines of the declaration. There is no fluent source builder, nor attribute, to mirror: the .NET
`SelectFromResponse`, `PagedBy...` and `MaxPages` are these lines.

```python
@capture(
    "5d9c3a54-3e1e-4b8f-a0c8-1f6c2b9d7e10",
    """
    capture CustomerCapture
      source api
        api CustomersApi
        route /customers
        poll 5m
        response data.items
        paging token meta.cursor as after
        pages 20
      key id
      append CustomerChanged
        when status
        status = $.status
    """,
)
class CustomerCapture: ...
```

`response` is the dot-separated path to the list in an enveloped response. `paging` is `url <path>` (the next page's URL),
`token <path> as <parameter>` (a next-page token sent as a query parameter) or `link` (the `rel="next"` target of the
`Link` header). `pages` is the most pages to follow, up to the kernel's `Captures:MaximumPages`; reaching it with pages
remaining fails the poll. They apply to HTTP external services. The client sends the text unchanged and the kernel
validates it, so `validate` reports a mistake in them with its line and column.

## Managing captures

`event_store.captures` is the whole surface, for declarations that come from somewhere else, such as an editor or
configuration, and for inspecting what is running:

```python
declaration = """
capture InvoiceCapture
  source api
    api InvoicingApi
    route /invoices
    poll 10m
  key id
  append InvoiceStatusChanged
    when status
    status = $.status
"""
capture_id = "5d9c3a54-3e1e-4b8f-a0c8-1f6c2b9d7e10"

problems = await event_store.captures.validate(declaration)
result = await event_store.captures.register(capture_id, declaration)
events = await event_store.captures.captured_events("InvoiceCapture", 20)
```

| Method | Does |
| --- | --- |
| `get_all()` | Every capture the store holds, running or not |
| `observe_all()` | The same, re-emitted on every change, as an async iterator |
| `register(id, declaration, start=True)` | Makes the kernel hold the declaration and run it; safe to repeat |
| `save(id, declaration)` | Saves under an id, replacing what was there. Does not start it |
| `validate(declaration)` | Checks a declaration without saving anything |
| `start(id)` | Starts it appending |
| `stop(id)` | Stops it. It stays saved |
| `delete(id)` | Removes it entirely |
| `captured_events(name, max_events)` | The events the capture appended, most recent first |

A declaration is text, so the first thing that can go wrong is that the kernel cannot make sense of it. That is an ordinary
outcome, so `save` and `register` return a `CaptureDeclarationResult` whose `is_success` says whether it took and whose
messages name a line and column. A call the kernel refuses outright raises `ChronicleCommandError`.

Events a capture already appended are facts. Stopping or deleting the capture changes nothing about them.

:::caution[The engine runs a subset of the language]
The kernel's capturing engine reads `api` and `events` sources and runs root-level `append` rules. `map`, `nested` and
`children` compile and validate, but are not applied at runtime.
:::
