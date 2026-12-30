# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""An external service is one endpoint - HTTP, gRPC or a database - registered under its name."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import externalservices_pb2 as contracts

from cratis_chronicle import ChronicleCommandError
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.external_services import ExternalServiceBuilder, ExternalServices


def test_an_http_endpoint_carries_its_url_authorization_and_headers() -> None:
    builder = (
        ExternalServiceBuilder()
        .http("https://api.example.com")
        .with_bearer_token("token")
        .with_header("X-Tenant", "acme")
    )

    endpoint = builder._contract("svc").Endpoint

    assert endpoint.Type == contracts.Http
    assert endpoint.Http.Url == "https://api.example.com"
    assert endpoint.Http.Authorization.Value1.Token == "token"
    assert dict(endpoint.Http.Headers) == {"X-Tenant": "acme"}


def test_a_grpc_endpoint_is_of_the_grpc_type_with_an_http_configuration() -> None:
    builder = (
        ExternalServiceBuilder()
        .grpc("https://spectrum.example.com")
        .with_bearer_token("token")
        .with_header("X-Tenant", "acme")
    )

    definition = builder._contract("spectrum")

    assert definition.Id == "spectrum"
    assert definition.Name == "spectrum"
    assert definition.Endpoint.Type == 3
    assert definition.Endpoint.Http.Url == "https://spectrum.example.com"
    assert definition.Endpoint.Http.Authorization.Value1.Token == "token"
    assert dict(definition.Endpoint.Http.Headers) == {"X-Tenant": "acme"}
    assert not definition.Endpoint.HasField("Database")


def test_a_database_endpoint_carries_its_connection() -> None:
    endpoint = (
        ExternalServiceBuilder()
        .postgre_sql("db", "data", "user", "pw", 5432)
        .with_option("sslmode", "require")
        ._contract("svc")
        .Endpoint
    )

    assert endpoint.Type == contracts.PostgreSql
    assert (endpoint.Database.Host, endpoint.Database.Port, endpoint.Database.Database) == ("db", 5432, "data")
    assert dict(endpoint.Database.Options) == {"sslmode": "require"}
    assert not endpoint.HasField("Http")


def test_the_last_endpoint_chosen_wins() -> None:
    grpc_then_http = ExternalServiceBuilder().grpc("https://a").http("https://b")._contract("svc").Endpoint
    grpc_then_database = (
        ExternalServiceBuilder().grpc("https://a").ms_sql("db", "data", "u", "p")._contract("svc").Endpoint
    )

    assert grpc_then_http.Type == contracts.Http
    assert grpc_then_database.Type == contracts.MsSql


def test_the_last_authorization_chosen_wins() -> None:
    builder = (
        ExternalServiceBuilder()
        .grpc("https://a")
        .with_basic_auth("u", "p")
        .with_oauth("https://auth", "id", "secret", "read")
    )

    authorization = builder._contract("svc").Endpoint.Http.Authorization

    assert authorization.Value2.Authority == "https://auth"
    assert authorization.Value2.Scope == "read"
    assert not authorization.HasField("Value0")


def _services(result: object) -> tuple[ExternalServices, AsyncMock]:
    add = AsyncMock(return_value=result)
    connection = Mock(spec=ChronicleConnection)
    connection.stub.return_value = SimpleNamespace(AddExternalServices=add)
    return ExternalServices(connection, "store"), add


@pytest.mark.asyncio
async def test_register_sends_the_definition_for_the_event_store() -> None:
    services, add = _services(contracts.CommandResult(IsAuthorized=True))

    await services.register("Spectrum", lambda builder: builder.grpc("https://spectrum.example.com"))

    request = add.call_args.args[0]
    assert request.EventStore == "store"
    assert [d.Name for d in request.ExternalServices] == ["Spectrum"]
    assert request.ExternalServices[0].Endpoint.Type == 3


@pytest.mark.asyncio
async def test_register_raises_when_the_kernel_refuses() -> None:
    services, _ = _services(contracts.CommandResult(IsAuthorized=False, AuthorizationFailureReason="no"))

    with pytest.raises(ChronicleCommandError):
        await services.register("Spectrum", lambda builder: builder.grpc("https://spectrum.example.com"))


def test_a_grpc_endpoint_without_a_descriptor_set_sends_no_schema_so_the_kernel_uses_reflection() -> None:
    endpoint = ExternalServiceBuilder().grpc("https://spectrum.example.com")._contract("spectrum").Endpoint

    assert not endpoint.HasField("Schema")


def test_a_grpc_endpoint_with_a_descriptor_set_sends_it_as_the_schema() -> None:
    endpoint = (
        ExternalServiceBuilder()
        .grpc("https://spectrum.example.com")
        .with_grpc_descriptor_set(b"\x0a\x14\x1e")
        ._contract("spectrum")
        .Endpoint
    )

    assert endpoint.Schema.Source == contracts.Descriptor
    assert endpoint.Schema.FileDescriptorSet == b"\x0a\x14\x1e"


def test_going_back_to_reflection_drops_the_descriptor_set() -> None:
    endpoint = (
        ExternalServiceBuilder()
        .grpc("https://spectrum.example.com")
        .with_grpc_descriptor_set(b"\x01")
        .with_grpc_reflection()
        ._contract("spectrum")
        .Endpoint
    )

    assert not endpoint.HasField("Schema")


def test_a_descriptor_set_is_read_from_a_file(tmp_path: Path) -> None:
    path = tmp_path / "spectrum.desc"
    path.write_bytes(b"\x07\x08\x09")

    endpoint = (
        ExternalServiceBuilder()
        .grpc("https://spectrum.example.com")
        .with_grpc_descriptor_set_file(path)
        ._contract("s")
        .Endpoint
    )

    assert endpoint.Schema.FileDescriptorSet == b"\x07\x08\x09"


def test_an_empty_descriptor_set_is_refused() -> None:
    with pytest.raises(ValueError):
        ExternalServiceBuilder().grpc("https://spectrum.example.com").with_grpc_descriptor_set(b"")


def test_a_descriptor_set_on_an_endpoint_that_is_not_grpc_is_refused_naming_the_service() -> None:
    builder = ExternalServiceBuilder().http("https://api.example.com").with_grpc_descriptor_set(b"\x01")

    with pytest.raises(ValueError, match="'api'"):
        builder._contract("api")


def test_a_managed_identity_carries_its_scope_and_client_id_instead_of_an_authorization() -> None:
    builder = ExternalServiceBuilder().http("https://api.example.com").with_bearer_token("old")
    endpoint = builder.with_managed_identity("api://orders/.default", "client-1")._contract("svc").Endpoint

    assert endpoint.Http.ManagedIdentity.Scope == "api://orders/.default"
    assert endpoint.Http.ManagedIdentity.ClientId == "client-1"
    assert not endpoint.Http.HasField("Authorization")


def test_the_system_assigned_identity_has_no_client_id() -> None:
    endpoint = (
        ExternalServiceBuilder().grpc("https://g.example.com").with_managed_identity("scope")._contract("svc").Endpoint
    )

    assert endpoint.Http.ManagedIdentity.ClientId == ""
    assert endpoint.Http.ManagedIdentity.Scope == "scope"


def test_choosing_another_authorization_after_a_managed_identity_replaces_it() -> None:
    endpoint = (
        ExternalServiceBuilder()
        .http("https://api.example.com")
        .with_managed_identity("scope")
        .with_bearer_token("token")
        ._contract("svc")
        .Endpoint
    )

    assert not endpoint.Http.HasField("ManagedIdentity")
    assert endpoint.Http.Authorization.Value1.Token == "token"


def test_a_managed_identity_needs_a_scope() -> None:
    with pytest.raises(ValueError, match="scope"):
        ExternalServiceBuilder().http("https://api.example.com").with_managed_identity(" ")


def test_an_operation_declares_the_stored_secrets_it_uses() -> None:
    operation = (
        ExternalServiceBuilder()
        .http("https://api.example.com")
        .allow_writes()
        .http_put_upsert(
            "Put",
            "/orders/{key}",
            lambda operation: (
                operation.with_secret_header("X-Api-Key", "orders-api-key")
                .with_secret_header("X-Customer-Token", "customer-{key}-token")
                .with_secret_value("client_secret", "orders-client-secret")
            ),
        )
        ._contract("svc")
        .Endpoint.Writes.Operations["Put"]
    )

    assert dict(operation.HeaderSecrets) == {"X-Api-Key": "orders-api-key", "X-Customer-Token": "customer-{key}-token"}
    assert dict(operation.BodySecrets) == {"client_secret": "orders-client-secret"}
    assert not operation.Headers
    assert not operation.BodyValues


def test_an_operation_without_secrets_declares_none() -> None:
    operation = (
        ExternalServiceBuilder()
        .http("https://api.example.com")
        .allow_writes()
        .http_put_upsert("Put", "/orders/{key}")
        ._contract("svc")
        .Endpoint.Writes.Operations["Put"]
    )

    assert not operation.HeaderSecrets
    assert not operation.BodySecrets


def test_the_environment_value_is_gone() -> None:
    from cratis_chronicle import HttpOperationBuilder

    assert not hasattr(HttpOperationBuilder, "with_environment_value")
