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
every connection). Descriptor sets need Chronicle 19.271.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from cratis_chronicle_contracts import externalservices_pb2 as contracts
from cratis_chronicle_contracts import externalservices_pb2_grpc

from ._wire import ensure_command_succeeded
from .connection import ChronicleConnection

__all__ = ["ExternalServiceBuilder", "ExternalServices"]

# The contracts this client installs may predate the gRPC endpoint type. Protobuf keeps an enum number it does not name,
# so the type is spelled by its number, which is what ``externalservices_pb2.Grpc`` is in newer contracts.
_GRPC = 3


class ExternalServiceBuilder:
    """Configures one external service: an HTTP, gRPC or database endpoint. The last endpoint chosen wins."""

    def __init__(self) -> None:
        self._type: int = contracts.Http
        self._url = ""
        self._authorization: contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization | None = (
            None
        )
        self._headers: dict[str, str] = {}
        self._options: dict[str, str] = {}
        self._host = ""
        self._port = 0
        self._database = ""
        self._username = ""
        self._password = ""
        self._grpc_descriptor_set: bytes | None = None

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
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value0=contracts.BasicAuthorization(Username=username, Password=password)
        )
        return self

    def with_bearer_token(self, token: str) -> ExternalServiceBuilder:
        """Bearer token authorization for an HTTP or gRPC endpoint."""
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value1=contracts.BearerTokenAuthorization(Token=token)
        )
        return self

    def with_oauth(self, authority: str, client_id: str, client_secret: str, scope: str = "") -> ExternalServiceBuilder:
        """OAuth client credentials for an HTTP or gRPC endpoint; the kernel acquires and refreshes the token."""
        self._authorization = contracts.OneOf_BasicAuthorization_BearerTokenAuthorization_OAuthAuthorization(
            Value2=contracts.OAuthAuthorization(
                Authority=authority, ClientId=client_id, ClientSecret=client_secret, Scope=scope
            )
        )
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
        if self._type in (contracts.Http, _GRPC):
            endpoint = contracts.ExternalServiceEndpoint(
                Type=cast(contracts.ExternalServiceEndpointType, self._type),
                Http=contracts.HttpEndpointConfiguration(
                    Url=self._url, Authorization=self._authorization, Headers=self._headers
                ),
                Schema=(
                    contracts.GrpcSchema(Source=contracts.Descriptor, FileDescriptorSet=self._grpc_descriptor_set)
                    if self._grpc_descriptor_set is not None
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
