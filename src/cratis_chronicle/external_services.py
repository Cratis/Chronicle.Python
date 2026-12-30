# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""External services: named HTTP, gRPC or database endpoints the kernel connects to for you.

A capture refers to an HTTP or gRPC service by name. Register one from a builder::

    await event_store.external_services.register(
        "Spectrum",
        lambda builder: builder.grpc("https://spectrum.example.com").with_bearer_token(token),
    )

A gRPC service is configured like an HTTP one (URL, authorization, headers sent as call metadata). A capture on it
names the method to call as its route, ``package.Service/Method``, and the kernel reads the method's types through
the server's reflection, so the server must have gRPC server reflection enabled. Registering a gRPC service needs a
kernel with gRPC external services.

A server without reflection is described by a protobuf descriptor set instead, which the kernel builds the method
from and never asks the server for its types::

    # protoc --descriptor_set_out=spectrum.desc --include_imports spectrum.proto
    await event_store.external_services.register(
        "Spectrum",
        lambda builder: builder.grpc("https://spectrum.example.com").with_grpc_descriptor_set_file("spectrum.desc"),
    )

What the client registers is what the kernel reads with, so register again when the service changes (a client does on
every connection). Descriptor sets need Chronicle 19.273.

A service can also be written to: the external service is then the storage of a read model, and nothing is materialized
in Chronicle. Declare the named operations on the service, with HTTP and gRPC shapes of their own::

    await event_store.external_services.register(
        "CustomersApi",
        lambda builder: (
            builder.http("https://api.example.com")
            .allow_writes()
            .http_put_upsert("PutCustomer", "/customers/{key}")
            .http_delete_remove("DeleteCustomer", "/customers/{key}")
            .http_get_read("GetCustomer", "/customers/{key}", lambda operation: operation.without_body())
        ),
    )

A write operation is idempotent when repeating it leaves the same result, which is what lets the state be replayed. An
HTTP operation takes that from its verb (GET, PUT and DELETE are idempotent, POST and PATCH are not) unless it says
``idempotent()`` or ``not_idempotent()``. A gRPC write has no verb and must state it::

    builder.grpc("https://ledger.example.com").allow_writes().grpc_upsert(
        "PutCustomer",
        "ledger.Customers/Put",
        "customer_id",
        "customer",
        idempotency=ExternalServiceIdempotency.IDEMPOTENT,
    )

and name them on the read model with :func:`external_service_sink`. Writes need a kernel with external service sinks.

A resource addressed by several values uses a placeholder per part of the composite key, in the path and in the query
string (``/groups/{group}/members/{member}``). An operation can also shape its request and say where in the response the
instance is::

    builder.http_upsert(
        "PatchMember",
        "PATCH",
        "/groups/{group}/members/{member}",
        lambda operation: operation.with_patch_body()
        .rename_property("display_name", "DisplayName")
        .omit_property("Id")
        .with_secret_value("password", "member-password"),
    ).http_read(
        "ListMembers",
        "GET",
        "/groups/{group}/members",
        lambda operation: operation.select_from_response("items").match_response("id", "{member}"),
    )

Shaping the request and the response selection need a kernel that has them.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar, cast

from cratis_chronicle_contracts import externalservices_pb2 as contracts
from cratis_chronicle_contracts import externalservices_pb2_grpc

from ._wire import ensure_command_succeeded
from .connection import ChronicleConnection

__all__ = [
    "ExternalServiceBuilder",
    "ExternalServiceIdempotency",
    "ExternalServiceReplay",
    "ExternalServiceSink",
    "ExternalServiceSinkTarget",
    "ExternalServices",
    "HttpOperationBuilder",
    "external_service_sink",
    "external_service_sink_of",
]

C = TypeVar("C", bound=type)
_SINK_ATTRIBUTE = "__chronicle_external_service_sink__"
_PLACEHOLDER = re.compile(r"\{[A-Za-z_][A-Za-z0-9_.\-]*\}")
_HTTP_METHODS = frozenset({"GET", "PUT", "POST", "PATCH", "DELETE"})
_GRPC_METHOD = re.compile(r"^[^/\s]+/[^/\s]+$")
EXTERNAL_SERVICE_SINK = "ExternalService"

# The contracts this client installs may predate the gRPC endpoint type. Protobuf keeps an enum number it does not name,
# so the type is spelled by its number, which is what ``externalservices_pb2.Grpc`` is in newer contracts.
_GRPC = 3


class ExternalServiceIdempotency(enum.Enum):
    """Whether repeating a write operation of an external service leaves the same result.

    This is the property of one operation. It is not the ``Idempotency-Key`` header or call metadata the kernel sends
    with every write (the mechanism a service can honor to make a write repeatable) and it is not the replay policy of
    a sink (what the sink allows, which can only narrow what its operations allow).
    """

    IDEMPOTENT = "Idempotent"
    """Repeating the operation leaves the same result, so a replay can go through it."""

    NOT_IDEMPOTENT = "NotIdempotent"
    """Repeating the operation can change the result again, so a replay cannot go through it."""


_IDEMPOTENCY_WIRE = {
    ExternalServiceIdempotency.IDEMPOTENT: contracts.Idempotent,
    ExternalServiceIdempotency.NOT_IDEMPOTENT: contracts.NotIdempotent,
}


class ExternalServiceReplay(enum.Enum):
    """Whether the state of a read model stored in an external service can be replayed.

    A replay policy only narrows what the write operations allow: ``ALLOWED`` over a write that is not idempotent is
    refused when the read model is registered.
    """

    ALLOWED = "Allowed"
    """Replay re-sends the writes with the same idempotency keys. Refused when a write operation the sink uses is not
    idempotent."""

    DISALLOWED = "Disallowed"
    """The observer is not replayable: nothing is re-sent."""

    DERIVED = "Derived"
    """Not stated: replay is allowed when every write operation the sink uses is idempotent, otherwise the observer is
    not replayable. This is the default."""


@dataclass(frozen=True, slots=True)
class ExternalServiceSinkTarget:
    """A further external service a read model is written to, after the first, and the operations to use on it."""

    service: str
    upsert: str
    read: str
    remove: str = ""


@dataclass(frozen=True, slots=True)
class ExternalServiceSink:
    """Stores a read model in a registered external service, by the names of the operations to use."""

    service: str
    upsert: str
    read: str
    remove: str = ""
    replay: ExternalServiceReplay = ExternalServiceReplay.DERIVED
    then: tuple[ExternalServiceSinkTarget, ...] = ()


def external_service_sink(
    service: str,
    *,
    upsert: str,
    read: str,
    remove: str = "",
    replay: ExternalServiceReplay = ExternalServiceReplay.DERIVED,
    then: Sequence[ExternalServiceSinkTarget] = (),
) -> Callable[[C], C]:
    """Store a read model, projected or reduced, in the external service ``service`` instead of in Chronicle.

    The external service is the storage: nothing is materialized in Chronicle and the read model is in the shape the
    service expects. ``upsert``, ``read`` and ``remove`` name operations declared when the service is registered (see
    :class:`ExternalServiceBuilder`) and the service must allow writes. ``read`` is required, because the previous state
    is read back from the service; without ``remove`` a removal is refused.

    ``replay`` is optional and only narrows what the write operations allow. Left out it is derived: the observer is
    replayable when every write operation the sink uses is idempotent. ``ExternalServiceReplay.DISALLOWED`` makes the
    observer not replayable. ``ExternalServiceReplay.ALLOWED`` over a write that is not idempotent is refused by the
    kernel when the read model is registered, with a message naming the operation. A passive read model has no
    storage, so it cannot have this sink.

    ``then`` lists further services the same state is written to, in order after the first. A removal goes the other
    way, the last service first, so a resource that depends on another is removed before the one it depends on. Every
    service needs a ``read`` operation and a service can be named only once.
    """
    for argument, value in (("service", service), ("upsert", upsert), ("read", read)):
        if not value or not value.strip():
            raise ValueError(f"an external service sink needs a {argument}")
    further = tuple(then)
    for target in further:
        for argument, value in (("service", target.service), ("upsert", target.upsert), ("read", target.read)):
            if not value or not value.strip():
                raise ValueError(f"a further external service of the sink needs a {argument}")
    names = [service.strip(), *(target.service.strip() for target in further)]
    if len(set(names)) != len(names):
        raise ValueError("an external service sink names the same service more than once")
    sink = ExternalServiceSink(service, upsert, read, remove, replay, further)

    def decorate(target: C) -> C:
        setattr(target, _SINK_ATTRIBUTE, sink)
        return target

    return decorate


def external_service_sink_of(cls: type) -> ExternalServiceSink | None:
    """The :class:`ExternalServiceSink` of a read model class, or ``None`` when it is stored in Chronicle."""
    return cls.__dict__.get(_SINK_ATTRIBUTE)


class HttpOperationBuilder:
    """Configures one HTTP operation of an external service."""

    def __init__(self) -> None:
        self._headers: dict[str, str] = {}
        self._empty_body = False
        self._body: int | None = None
        self._body_map: dict[str, str] = {}
        self._body_omit: list[str] = []
        self._body_values: dict[str, str] = {}
        self._header_secrets: dict[str, str] = {}
        self._body_secrets: dict[str, str] = {}
        self._response_path = ""
        self._response_match: dict[str, str] = {}
        self._idempotency: ExternalServiceIdempotency | None = None

    def idempotent(self) -> HttpOperationBuilder:
        """State that repeating the operation leaves the same result.

        The service honors the idempotency key the kernel sends, or the write is naturally repeatable. This overrides
        what the verb implies, such as for a POST.
        """
        self._idempotency = ExternalServiceIdempotency.IDEMPOTENT
        return self

    def not_idempotent(self) -> HttpOperationBuilder:
        """State that repeating the operation can change the result again, such as a PUT that appends.

        This overrides what the verb implies.
        """
        self._idempotency = ExternalServiceIdempotency.NOT_IDEMPOTENT
        return self

    def with_header(self, key: str, value: str) -> HttpOperationBuilder:
        """A header sent with this operation's request."""
        self._headers[key] = value
        return self

    def without_body(self) -> HttpOperationBuilder:
        """Send no request body, for an operation that does not take the read model as its body."""
        self._empty_body = True
        return self

    def with_patch_body(self) -> HttpOperationBuilder:
        """Send a JSON Patch (RFC 6902) of what differs between the state the service holds and the desired state.

        Only the top level properties are compared. Use it with an HTTP verb such as PATCH.
        """
        self._body = contracts.Patch
        return self

    def with_merge_patch_body(self) -> HttpOperationBuilder:
        """Send a JSON Merge Patch (RFC 7386) of what differs between the held state and the desired state."""
        self._body = contracts.MergePatch
        return self

    def rename_property(self, service_name: str, read_model_property: str) -> HttpOperationBuilder:
        """Send a read model property under another name in the request body."""
        self._body_map[service_name] = read_model_property
        return self

    def omit_property(self, read_model_property: str) -> HttpOperationBuilder:
        """Leave a read model property out of the request body, such as one the service owns."""
        self._body_omit.append(read_model_property)
        return self

    def with_value(self, service_name: str, value: str) -> HttpOperationBuilder:
        """Add a property with a fixed value to the request body."""
        self._body_values[service_name] = value
        return self

    def with_secret_header(self, header: str, secret_name: str) -> HttpOperationBuilder:
        """Send a header whose value is a stored secret, resolved by the kernel when the request is built.

        The secret is stored with ``event_store.secrets.set`` and never travels with the registration. ``secret_name``
        can hold ``{key}``, or a placeholder for a part of a composite key, so each instance is written with its own
        secret (``customer-{key}-token``).
        """
        self._header_secrets[header] = secret_name
        return self

    def with_secret_value(self, service_name: str, secret_name: str) -> HttpOperationBuilder:
        """Add a request body property whose value is a stored secret, resolved by the kernel when the request is built.

        ``secret_name`` can hold ``{key}`` as for :meth:`with_secret_header`. Only an HTTP operation can use secrets.
        """
        self._body_secrets[service_name] = secret_name
        return self

    def select_from_response(self, path: str) -> HttpOperationBuilder:
        """Say where in the response the instance is, or the list that holds it, as a dot separated path."""
        self._response_path = path
        return self

    def match_response(self, response_property: str, value_or_placeholder: str) -> HttpOperationBuilder:
        """Pick the instance out of a list in the response: the item whose property equals the value.

        The value is text or a placeholder such as ``{member}`` for a part of the key. When no item matches, the
        instance is absent.
        """
        self._response_match[response_property] = value_or_placeholder
        return self


class ExternalServiceBuilder:
    """Configures one external service: an HTTP, gRPC or database endpoint. The last endpoint chosen wins."""

    def __init__(self) -> None:
        self._type: int = contracts.Http
        self._url = ""
        self._authorization: contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization | None = (
            None
        )
        self._managed_identity: contracts.ManagedIdentityAuthorization | None = None
        self._headers: dict[str, str] = {}
        self._options: dict[str, str] = {}
        self._host = ""
        self._port = 0
        self._database = ""
        self._username = ""
        self._password = ""
        self._grpc_descriptor_set: bytes | None = None
        self._allow_writes = False
        self._operations: dict[str, contracts.ExternalServiceOperation] = {}
        self._http_operations: set[str] = set()
        self._grpc_operations: set[str] = set()

    def http(self, url: str) -> ExternalServiceBuilder:
        """An HTTP endpoint."""
        self._type = contracts.Http
        self._url = url
        return self

    def grpc(self, url: str) -> ExternalServiceBuilder:
        """A gRPC endpoint a capture can call a method on.

        The kernel asks the server's reflection for the method's types unless :meth:`with_grpc_descriptor_set`
        describes them.
        """
        self._type = _GRPC
        self._url = url
        return self

    def with_grpc_descriptor_set(self, descriptor_set: bytes) -> ExternalServiceBuilder:
        """Describe the messages of a gRPC endpoint with a protobuf descriptor set, so the server needs no reflection.

        ``descriptor_set`` is a serialized ``google.protobuf.FileDescriptorSet`` of the service and every file it
        imports, as ``protoc --descriptor_set_out=spectrum.desc --include_imports spectrum.proto`` writes it. It is a
        snapshot of the ``.proto`` the client has: what is registered is what the kernel reads with. Building fails for
        an endpoint that is not gRPC, and a descriptor set cannot be empty.
        """
        if not descriptor_set:
            raise ValueError("a gRPC descriptor set cannot be empty")
        self._grpc_descriptor_set = bytes(descriptor_set)
        return self

    def with_grpc_descriptor_set_file(self, path: str | Path) -> ExternalServiceBuilder:
        """:meth:`with_grpc_descriptor_set` with the set read from a file, now, so a missing file fails here."""
        return self.with_grpc_descriptor_set(Path(path).read_bytes())

    def with_grpc_reflection(self) -> ExternalServiceBuilder:
        """Have the kernel ask the gRPC server for its messages through reflection. That is the default."""
        self._grpc_descriptor_set = None
        return self

    def with_basic_auth(self, username: str, password: str) -> ExternalServiceBuilder:
        """Basic authorization for an HTTP or gRPC endpoint."""
        self._managed_identity = None
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value0=contracts.BasicAuthorization(Username=username, Password=password)
        )
        return self

    def with_bearer_token(self, token: str) -> ExternalServiceBuilder:
        """Bearer token authorization for an HTTP or gRPC endpoint."""
        self._managed_identity = None
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value1=contracts.BearerTokenAuthorization(Token=token)
        )
        return self

    def with_oauth(self, authority: str, client_id: str, client_secret: str, scope: str = "") -> ExternalServiceBuilder:
        """OAuth client credentials for an HTTP or gRPC endpoint; the kernel acquires and refreshes the token."""
        self._managed_identity = None
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value2=contracts.OAuthAuthorization(
                Authority=authority, ClientId=client_id, ClientSecret=client_secret, Scope=scope
            )
        )
        return self

    def with_managed_identity(self, scope: str, client_id: str | None = None) -> ExternalServiceBuilder:
        """Authorize with a managed or workload identity, so no secret is stored for the service.

        The kernel acquires the token when the service is called, for ``scope`` such as ``api://my-service/.default``,
        and only for an identity, scope and host the operator approved in the kernel's
        ``ExternalServices:ManagedIdentity`` configuration; registration is refused otherwise. Leave ``client_id`` out
        for the system-assigned identity. It replaces any other authorization of the service.
        """
        if not scope or not scope.strip():
            raise ValueError("managed identity needs the scope to request a token for")
        self._authorization = None
        self._managed_identity = contracts.ManagedIdentityAuthorization(ClientId=client_id or "", Scope=scope)
        return self

    def with_header(self, key: str, value: str) -> ExternalServiceBuilder:
        """A header sent with every HTTP request, or as metadata with every gRPC call."""
        self._headers[key] = value
        return self

    def ms_sql(self, host: str, database: str, username: str, password: str, port: int = 0) -> ExternalServiceBuilder:
        """A Microsoft SQL Server database endpoint. Leave ``port`` at 0 for the provider default."""
        return self._database_endpoint(contracts.MsSql, host, database, username, password, port)

    def postgre_sql(
        self, host: str, database: str, username: str, password: str, port: int = 0
    ) -> ExternalServiceBuilder:
        """A PostgreSQL database endpoint. Leave ``port`` at 0 for the provider default."""
        return self._database_endpoint(contracts.PostgreSql, host, database, username, password, port)

    def with_option(self, key: str, value: str) -> ExternalServiceBuilder:
        """A provider-specific option of a database endpoint's connection."""
        self._options[key] = value
        return self

    def allow_writes(self) -> ExternalServiceBuilder:
        """Let read models be written to this HTTP or gRPC service; without this, writes are refused."""
        self._allow_writes = True
        return self

    def http_upsert(
        self, name: str, method: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An HTTP operation that creates or replaces an instance.

        The ``route`` has ``{key}``, or a placeholder for a part of a composite key such as ``{group}``, where the key
        goes, in the path and in the query string.
        """
        return self._http_operation(name, contracts.Upsert, method, route, configure)

    def http_remove(
        self, name: str, method: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An HTTP operation that removes an instance. Without one, removals are refused."""
        return self._http_operation(name, contracts.Remove, method, route, configure)

    def http_read(
        self, name: str, method: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An HTTP operation that reads an instance back, so the previous state comes from the service."""
        return self._http_operation(name, contracts.Read, method, route, configure)

    def http_put_upsert(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An upsert with a PUT, which is idempotent unless ``not_idempotent()`` says otherwise."""
        return self.http_upsert(name, "PUT", route, configure)

    def http_post_upsert(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An upsert with a POST, which is not idempotent unless ``idempotent()`` says the service honors the key."""
        return self.http_upsert(name, "POST", route, configure)

    def http_patch_upsert(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """An upsert with a PATCH, which is not idempotent unless ``idempotent()`` says so."""
        return self.http_upsert(name, "PATCH", route, configure)

    def http_delete_remove(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """A removal with a DELETE, which is idempotent unless ``not_idempotent()`` says otherwise."""
        return self.http_remove(name, "DELETE", route, configure)

    def http_post_remove(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """A removal with a POST, which is not idempotent unless ``idempotent()`` says so."""
        return self.http_remove(name, "POST", route, configure)

    def http_get_read(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """A read with a GET. A read is always safe to repeat."""
        return self.http_read(name, "GET", route, configure)

    def http_post_read(
        self, name: str, route: str, configure: Callable[[HttpOperationBuilder], object] | None = None
    ) -> ExternalServiceBuilder:
        """A read with a POST. A read is always safe to repeat."""
        return self.http_read(name, "POST", route, configure)

    def grpc_upsert(
        self,
        name: str,
        method: str,
        key_field: str,
        body_field: str = "",
        *,
        idempotency: ExternalServiceIdempotency,
    ) -> ExternalServiceBuilder:
        """A unary gRPC method, ``package.Service/Method``, that creates or replaces an instance.

        The key goes in the request field ``key_field``; the read model is in ``body_field``, or is the request message
        itself when that is empty. ``idempotency`` is required: a method has no verb to imply it, and a replay can only
        go through idempotent writes.
        """
        return self._grpc_operation(name, contracts.Upsert, method, key_field, body_field, idempotency)

    def grpc_remove(
        self, name: str, method: str, key_field: str, *, idempotency: ExternalServiceIdempotency
    ) -> ExternalServiceBuilder:
        """A unary gRPC method that removes the instance whose key is in the request field ``key_field``.

        ``idempotency`` is required, as for :meth:`grpc_upsert`.
        """
        return self._grpc_operation(name, contracts.Remove, method, key_field, "", idempotency)

    def grpc_read(self, name: str, method: str, key_field: str) -> ExternalServiceBuilder:
        """A unary gRPC method that reads back the instance whose key is in the request field ``key_field``."""
        return self._grpc_operation(name, contracts.Read, method, key_field, "", None)

    def _http_operation(
        self,
        name: str,
        role: int,
        method: str,
        route: str,
        configure: Callable[[HttpOperationBuilder], object] | None,
    ) -> ExternalServiceBuilder:
        self._ensure_new_operation(name)
        verb = (method or "").strip().upper()
        if verb not in _HTTP_METHODS:
            raise ValueError(f"the method of operation '{name}' must be an HTTP verb, not '{method}'")
        operation = HttpOperationBuilder()
        if configure is not None:
            configure(operation)
        self._operations[name] = contracts.ExternalServiceOperation(
            Role=cast(contracts.ExternalServiceOperationRole, role),
            Method=verb,
            Route=route,
            Headers=operation._headers,
            Body=cast(
                contracts.ExternalServiceOperationBody,
                contracts.Empty if operation._empty_body else operation._body or contracts.ReadModel,
            ),
            BodyMap=operation._body_map,
            BodyOmit=operation._body_omit,
            BodyValues=operation._body_values,
            HeaderSecrets=operation._header_secrets,
            BodySecrets=operation._body_secrets,
            ResponsePath=operation._response_path,
            ResponseMatch=operation._response_match,
            Idempotency=(
                _IDEMPOTENCY_WIRE[operation._idempotency]
                if operation._idempotency is not None and role != contracts.Read
                else contracts.Unspecified
            ),
        )
        self._http_operations.add(name)
        return self

    def _grpc_operation(
        self,
        name: str,
        role: int,
        method: str,
        key_field: str,
        body_field: str,
        idempotency: ExternalServiceIdempotency | None,
    ) -> ExternalServiceBuilder:
        self._ensure_new_operation(name)
        if role != contracts.Read and not isinstance(idempotency, ExternalServiceIdempotency):
            raise ValueError(
                f"operation '{name}' needs an explicit idempotency: ExternalServiceIdempotency.IDEMPOTENT or "
                "NOT_IDEMPOTENT, as a gRPC method has no verb to imply it"
            )
        if not key_field or not key_field.strip():
            raise ValueError(f"operation '{name}' needs the request field the key of the instance goes in")
        self._operations[name] = contracts.ExternalServiceOperation(
            Role=cast(contracts.ExternalServiceOperationRole, role),
            Method=method,
            KeyField=key_field,
            BodyField=body_field,
            Idempotency=_IDEMPOTENCY_WIRE[idempotency] if idempotency is not None else contracts.Unspecified,
        )
        self._grpc_operations.add(name)
        return self

    def _ensure_new_operation(self, name: str) -> None:
        if not name or not name.strip():
            raise ValueError("an operation needs a name")
        if name in self._operations:
            raise ValueError(f"the operation '{name}' is declared twice")

    def _validate_operations(self, service: str) -> None:
        if self._http_operations and self._type != contracts.Http:
            names = ", ".join(sorted(self._http_operations))
            raise ValueError(
                f"the external service '{service}' declares HTTP operations ({names}), but it is not an HTTP endpoint"
            )
        if self._grpc_operations and self._type != _GRPC:
            names = ", ".join(sorted(self._grpc_operations))
            raise ValueError(
                f"the external service '{service}' declares gRPC operations ({names}), but it is not a gRPC endpoint"
            )
        if self._allow_writes and self._type not in (contracts.Http, _GRPC):
            raise ValueError(
                f"the external service '{service}' allows writes, but only an HTTP or gRPC service can be written to"
            )
        for name in sorted(self._http_operations):
            route = self._operations[name].Route
            if not _PLACEHOLDER.search(route):
                raise ValueError(
                    f"the route of operation '{name}' of the external service '{service}' must contain "
                    "'{key}', or a placeholder such as '{group}' for a part of the key, where the instance goes"
                )
            if "://" in route or route.startswith("//"):
                raise ValueError(
                    f"the route of operation '{name}' of the external service '{service}' "
                    "must be relative to the base address"
                )
        for name in sorted(self._grpc_operations):
            if not _GRPC_METHOD.match(self._operations[name].Method):
                raise ValueError(
                    f"the method of operation '{name}' of the external service '{service}' "
                    "must be 'package.Service/Method'"
                )

    def _database_endpoint(
        self, endpoint_type: int, host: str, database: str, username: str, password: str, port: int
    ) -> ExternalServiceBuilder:
        self._type = endpoint_type
        self._host = host
        self._database = database
        self._username = username
        self._password = password
        self._port = port
        return self

    def _contract(self, name: str) -> contracts.ExternalServiceDefinition:
        if self._grpc_descriptor_set is not None and self._type != _GRPC:
            raise ValueError(f"the external service '{name}' has a gRPC descriptor set, but it is not a gRPC endpoint")
        self._validate_operations(name)
        if self._type in (contracts.Http, _GRPC):
            endpoint = contracts.ExternalServiceEndpoint(
                Type=cast(contracts.ExternalServiceEndpointType, self._type),
                Http=contracts.HttpEndpointConfiguration(
                    Url=self._url,
                    Authorization=self._authorization,
                    ManagedIdentity=self._managed_identity,
                    Headers=self._headers,
                ),
                Schema=(
                    contracts.GrpcSchema(Source=contracts.Descriptor, FileDescriptorSet=self._grpc_descriptor_set)
                    if self._grpc_descriptor_set is not None
                    else None
                ),
                Writes=(
                    contracts.ExternalServiceWrites(AllowWrites=self._allow_writes, Operations=self._operations)
                    if self._allow_writes or self._operations
                    else None
                ),
            )
        else:
            endpoint = contracts.ExternalServiceEndpoint(
                Type=cast(contracts.ExternalServiceEndpointType, self._type),
                Database=contracts.DatabaseEndpointConfiguration(
                    Host=self._host,
                    Port=self._port,
                    Database=self._database,
                    Username=self._username,
                    Password=self._password,
                    Options=self._options,
                ),
            )
        return contracts.ExternalServiceDefinition(Id=name, Name=name, Endpoint=endpoint)


class ExternalServices:
    """Registers external services with the kernel."""

    def __init__(self, connection: ChronicleConnection, event_store: str) -> None:
        self._connection = connection
        self._event_store = event_store

    async def register(self, name: str, configure: Callable[[ExternalServiceBuilder], object]) -> None:
        """Register the external service ``name``, configured by ``configure``. The name is also its id.

        Raises :class:`~cratis_chronicle.ChronicleCommandError` when the kernel refuses the definition.
        """
        builder = ExternalServiceBuilder()
        configure(builder)
        stub = self._connection.stub(externalservices_pb2_grpc.ExternalServicesStub)
        result = await stub.AddExternalServices(
            contracts.AddExternalServicesRequest(
                EventStore=self._event_store, ExternalServices=[builder._contract(name)]
            )
        )
        ensure_command_succeeded(result, f"register the external service '{name}'")
