---
title: External services
description: Register named HTTP, gRPC and database endpoints with Chronicle from Python, so the kernel can reach systems outside Chronicle, such as an API a capture polls.
---

An external service is a named endpoint the Chronicle kernel connects to for you. See
[External Services](/chronicle/external-services/) for what one is. `event_store.external_services.register`
takes the service's name, which is also its id, and a function that configures the endpoint:

```python
await event_store.external_services.register(
    "CustomersApi",
    lambda builder: builder.http("https://api.example.com").with_bearer_token(token).with_header("X-Tenant", "acme"),
)
```

`register` raises `ChronicleCommandError` when the kernel refuses the definition.

## gRPC services

A gRPC service is registered like an HTTP one, with the same authorization and headers; the headers are sent as call
metadata. A capture on it names the method to call as its route, `package.Service/Method`, and the kernel reads the
method's types through the server's reflection, so **the server must have gRPC server reflection enabled**, unless you give
it a descriptor set. See [gRPC services](/chronicle/external-services/#grpc-services).

```python
await event_store.external_services.register(
    "Spectrum",
    lambda builder: builder.grpc("https://spectrum.example.com").with_bearer_token(token),
)
```

A server without reflection is described by a protobuf descriptor set instead, written with
`protoc --descriptor_set_out=spectrum.desc --include_imports spectrum.proto`. The kernel builds the method from it and
never asks the server for its types:

```python
await event_store.external_services.register(
    "Spectrum",
    lambda builder: (
        builder.grpc("https://spectrum.example.com")
        .with_grpc_descriptor_set_file("spectrum.desc")
        .with_bearer_token(token)
    ),
)
```

What the client registers is what the kernel reads with, so register again when the service changes (a client does on
every connection). `with_grpc_descriptor_set(bytes)` takes the bytes and `with_grpc_reflection()` goes back to the
default. Descriptor sets need Chronicle 19.273.

This needs a kernel with gRPC external services; an older kernel refuses the endpoint type.

## Authorization

`with_basic_auth`, `with_bearer_token` and `with_oauth` (authority, client id, client secret and an optional scope)
apply to HTTP and gRPC endpoints. The kernel acquires and refreshes OAuth tokens. A later call replaces an earlier
choice.

## Database services

`postgre_sql` and `ms_sql` take the host, database, username, password and an optional port (0 means the provider
default). `with_option` adds a provider-specific connection option.

```python
await event_store.external_services.register(
    "CustomersDb",
    lambda builder: builder.postgre_sql("db.example.com", "customers", "postgres", password, 5432),
)
```

The last endpoint chosen wins. Registering a database service does not make it a capture source; a capture needs an
HTTP or gRPC service.
