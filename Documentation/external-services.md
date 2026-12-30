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
        .http_put_upsert("PutCustomer", "/customers/{key}", lambda operation: operation.with_header("X-Mode", "full"))
        .http_delete_remove("DeleteCustomer", "/customers/{key}")
        .http_get_read("GetCustomer", "/customers/{key}", lambda operation: operation.without_body())
    ),
)
```

An HTTP operation takes a name and a route relative to the service's address, with `{key}` where the key of the
instance goes. The verb is part of the builder method: `http_put_upsert`, `http_post_upsert`, `http_patch_upsert`,
`http_delete_remove`, `http_post_remove`, `http_get_read` and `http_post_read`. The generic `http_upsert`,
`http_remove` and `http_read` take the verb (`GET`, `PUT`, `POST`, `PATCH` or `DELETE`) as an argument and keep working.
The optional function adds headers with `with_header` and drops the request body with `without_body()`; otherwise the
read model is the body.

### Idempotent operations

Replaying a read model into a service is safe only when repeating a write leaves the same result. That is a property of
each write operation (an upsert or a remove; a read is always safe to repeat), and three terms are easy to mix up:

| Term | What it is |
| --- | --- |
| Idempotent operation | The author's statement that repeating one write operation leaves the same result. Declared per operation with `idempotent()` / `not_idempotent()` or, for gRPC, `ExternalServiceIdempotency` |
| Idempotency key | The mechanism: the stable `Idempotency-Key` header (HTTP) or `idempotency-key` metadata (gRPC) the kernel sends with every write, the same for a redelivered or replayed step. A service that honors it can make a write repeatable |
| Replay policy | What the [sink](external-service-sinks.md#replay) allows. It can only narrow what the operations allow |

An HTTP operation takes its idempotency from the verb (RFC 9110): `GET`, `PUT` and `DELETE` are idempotent, `POST` and
`PATCH` are not. `idempotent()` and `not_idempotent()` on the operation override the verb, such as for a `POST` to a
service that honors the idempotency key, or a `PUT` that appends:

```python
await event_store.external_services.register(
    "OrdersApi",
    lambda builder: (
        builder.http("https://orders.example.com")
        .allow_writes()
        .http_post_upsert("CreateOrder", "/orders/{key}", lambda operation: operation.idempotent())
        .http_delete_remove("CancelOrder", "/orders/{key}", lambda operation: operation.not_idempotent())
        .http_get_read("GetOrder", "/orders/{key}")
    ),
)
```

A statement on a read operation is ignored. A service, and so a sink, can be replayed only when every write operation
the sink uses is idempotent.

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
                .with_secret_value("password", "member-password")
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

`with_merge_patch_body()` sends a JSON Merge Patch, and `with_value` adds a fixed value. `with_secret_value` takes the
value from a [stored secret](#stored-secrets) instead, so a secret is never stored in the registration or an event. A
patch is computed from what differs between the state the service
holds and the desired state, over the top level properties. See the
[external service sink](https://www.cratis.io/chronicle/sinks/external-service/) for what the kernel does with them.

```python
await event_store.external_services.register(
    "Ledger",
    lambda builder: (
        builder.grpc("https://ledger.example.com")
        .allow_writes()
        .grpc_upsert(
            "PutAccount",
            "ledger.Accounts/Put",
            "account_id",
            "account",
            idempotency=ExternalServiceIdempotency.IDEMPOTENT,
        )
        .grpc_remove(
            "CloseAccount",
            "ledger.Accounts/Close",
            "account_id",
            idempotency=ExternalServiceIdempotency.NOT_IDEMPOTENT,
        )
        .grpc_read("GetAccount", "ledger.Accounts/Get", "account_id")
    ),
)
```

A gRPC operation names a unary method, `package.Service/Method`, and the request field the key goes in. `grpc_upsert`
takes the field the read model goes in as an optional fourth argument; leave it out and the read model is the request
message.

A gRPC method has no verb to imply whether repeating it is safe, so `grpc_upsert` and `grpc_remove` require a keyword
`idempotency`: `ExternalServiceIdempotency.IDEMPOTENT` or `NOT_IDEMPOTENT`. Leaving it out is a `TypeError`. This client
is not published yet, so the older form without it is gone rather than deprecated. Chronicle treats a gRPC write
that reaches the kernel without a statement as not idempotent.

The client refuses an invalid declaration when the service is built, with a `ValueError`: an HTTP verb that is not one of
those above, a route without a placeholder or that is not relative, a gRPC method that is not `package.Service/Method`, a gRPC
operation without a key field, a gRPC write without an idempotency, a duplicate operation name, HTTP operations on a gRPC service (or the reverse), and
`allow_writes()` on a database service. The kernel validates the same rules again on registration. Writing needs a kernel
with external service sinks.

## Authorization

`with_basic_auth`, `with_bearer_token` and `with_oauth` (authority, client id, client secret and an optional scope)
apply to HTTP and gRPC endpoints. The kernel acquires and refreshes OAuth tokens. A later call replaces an earlier
choice. The kernel encrypts these credentials at rest with its encryption certificate, and never returns them when
services are read back.

`with_managed_identity(scope, client_id=None)` stores no secret at all: the kernel acquires the token with its own
managed or workload identity when the service is called, for the scope you name. Leave `client_id` out for the
system-assigned identity. It is accepted only for an identity, scope and host the operator approved in the kernel's
`ExternalServices:ManagedIdentity` configuration, and it replaces any other authorization:

```python
await event_store.external_services.register(
    "OrdersApi",
    lambda builder: builder.http("https://orders.example.com").with_managed_identity(
        "api://<orders-application-id>/.default"
    ),
)
```

Registering needs a kernel with managed identity authorization.

## Stored secrets

`event_store.secrets` is a write-only store of values the kernel keeps for you. `set(name, value, scope)` stores one,
`remove(name, scope)` deletes it (and says whether it existed) and `list()` returns names, scopes and modification time:
there is no way to read a value back. The scope is `SecretScope.EVENT_STORE` (the default, visible to every namespace of
the store), `SecretScope.NAMESPACE` (the namespace of the event store object you set it through, which takes precedence)
or `SecretScope.GLOBAL` (every event store; setting it needs an administrator).

```python
await event_store.secrets.set("orders-api-key", api_key)
await event_store.secrets.set("orders-api-key", tenant_key, SecretScope.NAMESPACE)
```

An HTTP operation refers to a stored secret by name with `with_secret_header(header, secret_name)` and
`with_secret_value(property, secret_name)`; the kernel resolves it when it builds the request. The name can hold `{key}`,
or a placeholder for a part of a composite key, so each instance gets its own secret. Store the secret before registering
the service: a plain name that is stored in no scope the event store sees is refused at registration. gRPC operations
cannot use stored secrets. The earlier `with_environment_value` (a value read from the kernel's environment) is removed,
and the kernel refuses `{env:NAME}`; use a stored secret instead.

```python
await event_store.external_services.register(
    "OrdersApi",
    lambda builder: (
        builder.http("https://orders.example.com")
        .allow_writes()
        .http_put_upsert(
            "PutOrder",
            "/orders/{key}",
            lambda operation: (
                operation.with_secret_header("X-Api-Key", "orders-api-key")
                .with_secret_header("X-Customer-Token", "customer-{key}-token")
                .with_secret_value("client_secret", "orders-client-secret")
            ),
        )
    ),
)
```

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
