# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""A read model stored in an external service: the operations on the service and the sink that names them."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import externalservices_pb2 as contracts
from cratis_chronicle_contracts import observation_reducers_pb2, projections_pb2, readmodels_pb2

from cratis_chronicle import (
    EventStore,
    ExternalServiceBuilder,
    ExternalServiceReplay,
    ExternalServiceSinkTarget,
    ProjectionBuilder,
    event_type,
    external_service_sink,
    parse_connection_string,
    projection,
    read_model,
    reducer,
)
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.errors import InvalidArtifactError
from cratis_chronicle.external_services import external_service_sink_of


def _http() -> ExternalServiceBuilder:
    return ExternalServiceBuilder().http("https://api.example.com")


def _grpc() -> ExternalServiceBuilder:
    return ExternalServiceBuilder().grpc("https://ledger.example.com")


# ---- the operations on the service ----


def test_a_service_without_operations_sends_no_write_part() -> None:
    assert not _http()._contract("svc").Endpoint.HasField("Writes")


def test_http_operations_carry_role_verb_route_headers_and_body() -> None:
    endpoint = (
        _http()
        .allow_writes()
        .http_upsert("Put", "put", "/customers/{key}", lambda operation: operation.with_header("X-Mode", "full"))
        .http_remove("Delete", "DELETE", "/customers/{key}")
        .http_read("Get", "GET", "/customers/{key}", lambda operation: operation.without_body())
        ._contract("svc")
        .Endpoint
    )

    writes = endpoint.Writes
    assert writes.AllowWrites is True
    assert set(writes.Operations) == {"Put", "Delete", "Get"}
    put, delete, get = writes.Operations["Put"], writes.Operations["Delete"], writes.Operations["Get"]
    assert (put.Role, put.Method, put.Route, put.Body) == (
        contracts.Upsert,
        "PUT",
        "/customers/{key}",
        contracts.ReadModel,
    )
    assert dict(put.Headers) == {"X-Mode": "full"}
    assert (delete.Role, delete.Method) == (contracts.Remove, "DELETE")
    assert (get.Role, get.Body) == (contracts.Read, contracts.Empty)
    assert put.KeyField == "" and put.BodyField == ""


def test_grpc_operations_carry_role_method_and_field_mapping() -> None:
    endpoint = (
        _grpc()
        .allow_writes()
        .grpc_upsert("Put", "ledger.Accounts/Put", "account_id", "account")
        .grpc_remove("Close", "ledger.Accounts/Close", "account_id")
        .grpc_read("Get", "ledger.Accounts/Get", "account_id")
        ._contract("ledger")
        .Endpoint
    )

    operations = endpoint.Writes.Operations
    assert endpoint.Type == 3
    assert (operations["Put"].Role, operations["Put"].Method) == (contracts.Upsert, "ledger.Accounts/Put")
    assert (operations["Put"].KeyField, operations["Put"].BodyField) == ("account_id", "account")
    assert operations["Close"].Role == contracts.Remove
    assert (operations["Get"].Role, operations["Get"].BodyField) == (contracts.Read, "")
    assert operations["Get"].Route == ""


def test_operations_without_allow_writes_are_sent_with_writes_not_allowed() -> None:
    writes = _http().http_read("Get", "GET", "/c/{key}")._contract("svc").Endpoint.Writes

    assert writes.AllowWrites is False
    assert "Get" in writes.Operations


@pytest.mark.parametrize(
    ("declare", "message"),
    [
        (lambda b: b.http_upsert("Put", "FETCH", "/c/{key}"), "must be an HTTP verb"),
        (lambda b: b.http_upsert("Put", "PUT", "/customers"), "must contain '{key}'"),
        (lambda b: b.http_upsert("Put", "PUT", "https://other.example.com/c/{key}"), "must be relative"),
        (lambda b: b.http_upsert("Put", "PUT", "/c/{key}").http_read("Put", "GET", "/c/{key}"), "declared twice"),
        (lambda b: b.http_upsert(" ", "PUT", "/c/{key}"), "needs a name"),
        (lambda b: b.grpc_upsert("Put", "ledger.Accounts/Put", "id"), "declares gRPC operations"),
    ],
)
def test_an_invalid_http_service_is_refused_when_built(declare, message: str) -> None:  # type: ignore[no-untyped-def]
    builder = _http()
    with pytest.raises(ValueError, match=message):
        declare(builder)
        builder._contract("svc")


@pytest.mark.parametrize(
    ("declare", "message"),
    [
        (lambda b: b.grpc_upsert("Put", "Put", "id"), r"must be 'package.Service/Method'"),
        (lambda b: b.grpc_upsert("Put", "a.B/C/D", "id"), r"must be 'package.Service/Method'"),
        (lambda b: b.grpc_upsert("Put", "a.B/C", ""), "needs the request field"),
        (lambda b: b.http_upsert("Put", "PUT", "/c/{key}"), "declares HTTP operations"),
    ],
)
def test_an_invalid_grpc_service_is_refused_when_built(declare, message: str) -> None:  # type: ignore[no-untyped-def]
    builder = _grpc()
    with pytest.raises(ValueError, match=message):
        declare(builder)
        builder._contract("ledger")


def test_a_database_service_cannot_allow_writes() -> None:
    builder = ExternalServiceBuilder().postgre_sql("db", "data", "u", "p").allow_writes()

    with pytest.raises(ValueError, match="only an HTTP or gRPC service"):
        builder._contract("db")


@pytest.mark.asyncio
async def test_register_sends_the_operations_to_the_kernel() -> None:
    from cratis_chronicle.external_services import ExternalServices

    add = AsyncMock(return_value=contracts.CommandResult(IsAuthorized=True))
    connection = SimpleNamespace(stub=lambda _: SimpleNamespace(AddExternalServices=add))

    await ExternalServices(connection, "store").register(  # type: ignore[arg-type]
        "CustomersApi", lambda builder: builder.http("https://a").allow_writes().http_upsert("Put", "PUT", "/c/{key}")
    )

    endpoint = add.call_args.args[0].ExternalServices[0].Endpoint
    assert endpoint.Writes.AllowWrites is True
    assert endpoint.Writes.Operations["Put"].Route == "/c/{key}"


# ---- the sink on the read model ----


def test_the_sink_names_the_service_its_operations_and_replay() -> None:
    @external_service_sink("CustomersApi", upsert="Put", read="Get", remove="Delete")
    @dataclass
    class Customer:
        name: str = ""

    sink = external_service_sink_of(Customer)

    assert sink is not None
    assert (sink.service, sink.upsert, sink.read, sink.remove) == ("CustomersApi", "Put", "Get", "Delete")
    assert sink.replay == ExternalServiceReplay.ALLOWED


def test_a_read_model_without_the_sink_is_stored_in_chronicle() -> None:
    @dataclass
    class Plain:
        name: str = ""

    assert external_service_sink_of(Plain) is None


def test_the_sink_is_not_inherited_by_a_subclass_read_model() -> None:
    @external_service_sink("CustomersApi", upsert="Put", read="Get")
    @dataclass
    class Customer:
        name: str = ""

    class Derived(Customer):
        pass

    assert external_service_sink_of(Derived) is None


@pytest.mark.parametrize(
    "arguments", [{"service": "", "upsert": "Put", "read": "Get"}, {"service": "s", "upsert": " ", "read": "Get"}]
)
def test_a_sink_needs_a_service_and_an_upsert(arguments: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="needs a"):
        external_service_sink(**arguments)


def test_a_sink_needs_a_read_operation_because_state_is_read_back() -> None:
    with pytest.raises(ValueError, match="needs a read"):
        external_service_sink("CustomersApi", upsert="Put", read="")


# ---- registration of the read model, projection and reducer ----


@event_type(id="customer-renamed")
@dataclass
class CustomerRenamed:
    name: str


@external_service_sink(
    "CustomersApi", upsert="Put", read="Get", remove="Delete", replay=ExternalServiceReplay.DISALLOWED
)
@read_model(id="customers")
@dataclass
class Customer:
    name: str = ""


@projection(Customer)
class CustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name", from_="name")


@reducer(Customer, id="customer-reducer")
class CustomerReducer:
    def renamed(self, event: CustomerRenamed, current: Customer | None) -> Customer:
        return Customer(event.name)


@pytest.fixture
async def session(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[tuple[EventStore, SimpleNamespace]]:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    connection.lifecycle.mark_connected("connection")
    registration: asyncio.Future[observation_reducers_pb2.ReducerMessage] = asyncio.Future()

    class Observe:
        def __init__(self, requests: AsyncIterator[observation_reducers_pb2.ReducerMessage]) -> None:
            self._requests = requests

        async def __aiter__(self) -> AsyncIterator[observation_reducers_pb2.ReduceOperationMessage]:
            registration.set_result(await anext(self._requests))
            await asyncio.Event().wait()
            yield  # pragma: no cover - released only when the test stops observation

        def cancel(self) -> None:
            pass

    stub = SimpleNamespace(Observe=Observe, registration=registration, Register=AsyncMock(), RegisterMany=AsyncMock())
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    store = EventStore(connection, "warehouse", "testing")
    try:
        yield store, stub
    finally:
        await store.stop()


def _assert_external_sink(definition: readmodels_pb2.ReadModelDefinition) -> None:
    sink = definition.Sink
    assert sink.TypeId == "ExternalService"
    assert sink.HasField("ConfigurationId")
    configuration = sink.ExternalService
    assert (configuration.Service, configuration.Upsert, configuration.Remove, configuration.Read) == (
        "CustomersApi",
        "Put",
        "Delete",
        "Get",
    )
    assert configuration.Replay == readmodels_pb2.ExternalServiceReplay.Value("Disallowed")


async def test_a_read_model_registers_with_the_external_service_sink(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session

    await store.read_models.register(Customer)

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    _assert_external_sink(definition)


async def test_a_projected_read_model_registers_with_the_external_service_sink(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session
    store.projections._registrant = ""

    await store.projections.register(CustomerProjection())

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    _assert_external_sink(definition)
    assert definition.ObserverType == readmodels_pb2.Projection
    assert stub.Register.call_args.args[0].Projections[0].ReadModel == "customers"
    assert isinstance(stub.Register.call_args.args[0], projections_pb2.RegisterRequest)


async def test_a_reduced_read_model_registers_with_the_external_service_sink(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session

    await store.reducers.register(CustomerReducer())
    await asyncio.wait_for(stub.registration, 2)

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    _assert_external_sink(definition)
    assert definition.ObserverType == readmodels_pb2.Reducer


async def test_replay_is_allowed_unless_the_sink_says_otherwise(session: tuple[EventStore, SimpleNamespace]) -> None:
    store, stub = session

    @external_service_sink("CustomersApi", upsert="Put", read="Get")
    @dataclass
    class Allowed:
        name: str = ""

    await store.read_models.register(Allowed)

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    assert definition.Sink.ExternalService.Replay == readmodels_pb2.ExternalServiceReplay.Value("Allowed")
    assert definition.Sink.ExternalService.Remove == ""


async def test_a_passive_read_model_cannot_be_stored_in_an_external_service(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session

    @external_service_sink("CustomersApi", upsert="Put", read="Get")
    @read_model(passive=True)
    @dataclass
    class Passive:
        name: str = ""

    with pytest.raises(InvalidArtifactError, match="no storage"):
        await store.read_models.register(Passive)
    stub.RegisterMany.assert_not_awaited()


async def test_an_external_service_read_model_cannot_also_name_another_sink(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session

    with pytest.raises(InvalidArtifactError, match="cannot also use"):
        await store.read_models.register(Customer, sink_type="SQL")
    stub.RegisterMany.assert_not_awaited()


async def test_the_decorators_work_in_either_order(session: tuple[EventStore, SimpleNamespace]) -> None:
    store, stub = session

    @read_model(id="ordered")
    @external_service_sink("CustomersApi", upsert="Put", read="Get")
    @dataclass
    class Ordered:
        name: str = ""

    await store.read_models.register(Ordered)

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    assert definition.Sink.TypeId == "ExternalService"
    assert definition.Type.Identifier == "ordered"


# ---- composite keys, shaped requests and several services ----


def test_a_route_can_use_the_parts_of_a_composite_key() -> None:
    operation = (
        _http()
        .allow_writes()
        .http_read("Get", "GET", "/groups/{group}/members/{member}")
        ._contract("svc")
        .Endpoint.Writes.Operations["Get"]
    )

    assert operation.Route == "/groups/{group}/members/{member}"


def test_a_route_without_any_placeholder_is_refused() -> None:
    with pytest.raises(ValueError, match="placeholder"):
        _http().allow_writes().http_read("Get", "GET", "/members")._contract("svc")


def test_an_operation_shapes_the_request_and_selects_the_instance() -> None:
    operations = (
        _http()
        .allow_writes()
        .http_upsert(
            "Patch",
            "PATCH",
            "/groups/{group}/members/{member}",
            lambda operation: (
                operation.with_patch_body()
                .rename_property("display_name", "DisplayName")
                .omit_property("Id")
                .with_value("source", "chronicle")
                .with_environment_value("password", "MEMBER_PASSWORD")
            ),
        )
        .http_read(
            "List",
            "GET",
            "/groups/{group}/members",
            lambda operation: operation.select_from_response("items").match_response("id", "{member}"),
        )
        ._contract("svc")
        .Endpoint.Writes.Operations
    )

    patch, listing = operations["Patch"], operations["List"]
    assert patch.Body == contracts.Patch
    assert dict(patch.BodyMap) == {"display_name": "DisplayName"}
    assert list(patch.BodyOmit) == ["Id"]
    assert dict(patch.BodyValues) == {"source": "chronicle", "password": "{env:MEMBER_PASSWORD}"}
    assert listing.ResponsePath == "items"
    assert dict(listing.ResponseMatch) == {"id": "{member}"}


def test_a_merge_patch_is_its_own_body_kind() -> None:
    operation = (
        _http()
        .allow_writes()
        .http_upsert("Merge", "PATCH", "/m/{key}", lambda operation: operation.with_merge_patch_body())
        ._contract("svc")
        .Endpoint.Writes.Operations["Merge"]
    )

    assert operation.Body == contracts.MergePatch


def test_a_sink_lists_further_services_in_order() -> None:
    @external_service_sink(
        "DirectoryApi",
        upsert="PutUser",
        read="GetUser",
        then=[
            ExternalServiceSinkTarget(
                "GroupsApi", upsert="PutMembership", read="GetMembership", remove="DeleteMembership"
            )
        ],
    )
    @dataclass
    class User:
        name: str = ""

    sink = external_service_sink_of(User)

    assert sink is not None
    assert [(target.service, target.remove) for target in sink.then] == [("GroupsApi", "DeleteMembership")]


def test_a_sink_cannot_name_a_service_twice() -> None:
    with pytest.raises(ValueError, match="more than once"):
        external_service_sink(
            "DirectoryApi",
            upsert="Put",
            read="Get",
            then=[ExternalServiceSinkTarget("DirectoryApi", upsert="Put", read="Get")],
        )


def test_a_further_service_needs_a_read_operation() -> None:
    with pytest.raises(ValueError, match="needs a read"):
        external_service_sink(
            "DirectoryApi",
            upsert="Put",
            read="Get",
            then=[ExternalServiceSinkTarget("GroupsApi", upsert="Put", read="")],
        )


async def test_further_services_are_registered_in_order(session: tuple[EventStore, SimpleNamespace]) -> None:
    store, stub = session

    @external_service_sink(
        "DirectoryApi",
        upsert="PutUser",
        read="GetUser",
        then=[
            ExternalServiceSinkTarget("MailboxApi", upsert="PutMailbox", read="GetMailbox"),
            ExternalServiceSinkTarget(
                "GroupsApi", upsert="PutMembership", read="GetMembership", remove="DeleteMembership"
            ),
        ],
    )
    @dataclass
    class User:
        name: str = ""

    await store.read_models.register(User)

    (definition,) = stub.RegisterMany.call_args.args[0].ReadModels
    assert [target.Service for target in definition.Sink.ExternalService.Then] == ["MailboxApi", "GroupsApi"]
    assert definition.Sink.ExternalService.Then[1].Remove == "DeleteMembership"
