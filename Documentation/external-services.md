---
title: External services
description: Register named HTTP, gRPC and database endpoints with Chronicle from Python, so the kernel can reach systems outside Chronicle, such as an API a capture polls or a service that stores a read model.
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

## Write operations

An HTTP or gRPC service can also be the storage of a read model. Declare its named operations on the service, with
separate shapes for HTTP and gRPC, and call `allow_writes()`: writes are refused unless the service allows them. The
roles are upsert, remove and read. The operations are only declared here; a read model names them with
[`@external_service_sink`](external-service-sinks.md).

```python
await event_store.external_services.register(
    "CustomersApi",
    lambda builder: (
        builder.http("https://api.example.com")
        .allow_writes()
        .http_upsert(
            "PutCustomer", "PUT", "/customers/{key}", lambda operation: operation.with_header("X-Mode", "full")
        )
        .http_remove("DeleteCustomer", "DELETE", "/customers/{key}")
        .http_read("GetCustomer", "GET", "/customers/{key}", lambda operation: operation.without_body())
    ),
)
```

An HTTP operation takes a name, a verb (`GET`, `PUT`, `POST`, `PATCH` or `DELETE`) and a route relative to the service's
address, with `{key}` where the key of the instance goes. The optional function adds headers with `with_header` and
drops the request body with `without_body()`; otherwise the read model is the body.

A resource addressed by several values uses a placeholder for each part of the composite key, in the path and in the
query string, such as `/groups/{group}/members/{member}?force=true`. A route needs at least one placeholder.

An operation can also shape its request and say where in the response the instance is:

```python
await event_store.external_services.register(
    "GroupsApi",
    lambda builder: (
        builder.http("https://groups.example.com")
        .allow_writes()
        .http_upsert(
            "PatchMember",
            "PATCH",
            "/groups/{group}/members/{member}",
            lambda operation: (
                operation.with_patch_body()
                .rename_property("display_name", "DisplayName")
                .omit_property("Id")
                .with_environment_value("password", "MEMBER_PASSWORD")
            ),
        )
        .http_read(
            "ListMembers",
            "GET",
            "/groups/{group}/members",
            lambda operation: operation.select_from_response("items").match_response("id", "{member}"),
        )
    ),
)
```

`with_merge_patch_body()` sends a JSON Merge Patch, and `with_value` adds a fixed value. `with_environment_value` names an
environment variable of the Chronicle server that the value is read from when the request is built, so a secret is
never stored in the registration or an event. A patch is computed from what differs between the state the service
holds and the desired state, over the top level properties. See the
[external service sink](https://www.cratis.io/chronicle/sinks/external-service/) for what the kernel does with them.

```python
await event_store.external_services.register(
    "Ledger",
    lambda builder: (
        builder.grpc("https://ledger.example.com")
        .allow_writes()
        .grpc_upsert("PutAccount", "ledger.Accounts/Put", "account_id", "account")
        .grpc_remove("CloseAccount", "ledger.Accounts/Close", "account_id")
        .grpc_read("GetAccount", "ledger.Accounts/Get", "account_id")
    ),
)
```

A gRPC operation names a unary method, `package.Service/Method`, and the request field the key goes in. `grpc_upsert`
takes the field the read model goes in as a last argument; leave it out and the read model is the request message.

The client refuses an invalid declaration when the service is built, with a `ValueError`: an HTTP verb that is not one of
those above, a route without a placeholder or that is not relative, a gRPC method that is not `package.Service/Method`, a gRPC
operation without a key field, a duplicate operation name, HTTP operations on a gRPC service (or the reverse), and
`allow_writes()` on a database service. The kernel validates the same rules again on registration. Writing needs a kernel
with external service sinks.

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
