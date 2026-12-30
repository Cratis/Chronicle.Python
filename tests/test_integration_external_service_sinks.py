# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""External service sinks end to end: a live kernel writes a read model to a service the test hosts.

The test process hosts the external service (an HTTP server and a gRPC server) and the kernel, in a container, calls it
on ``CHRONICLE_TEST_HOST_ADDRESS`` (``host.docker.internal`` by default). The kernel container needs that name to
resolve to the host: ``docker run --add-host host.docker.internal:host-gateway`` or, in a workflow service container,
``options: --add-host host.docker.internal:host-gateway``. Run with ``CHRONICLE_CONNECTION_STRING`` set, like the other
integration specs.
"""

import asyncio
import json
import os
import threading
import uuid
from collections.abc import Callable, Iterator
from concurrent import futures
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, TypeVar

import grpc
import pytest
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

from cratis_chronicle import (
    Artifacts,
    ChronicleClient,
    EventStore,
    ExternalServiceBuilder,
    ExternalServiceIdempotency,
    ExternalServiceReplay,
    ProjectionBuilder,
    correlation,
    event_type,
    external_service_sink,
    projection,
    read_model,
    reducer,
)

CONNECTION_STRING = os.environ.get("CHRONICLE_CONNECTION_STRING")
HOST_ADDRESS = os.environ.get("CHRONICLE_TEST_HOST_ADDRESS", "host.docker.internal")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not CONNECTION_STRING, reason="CHRONICLE_CONNECTION_STRING names no kernel"),
]
T = TypeVar("T")


@dataclass
class Call:
    """One call the external service received."""

    verb: str
    target: str
    headers: dict[str, str]
    body: dict[str, Any] | None


@dataclass
class Recorder:
    """What a test service saw and what it stores. The services are shared, so tests read by their own keys."""

    calls: list[Call] = field(default_factory=list)
    stored: dict[str, dict[str, Any]] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def record(self, call: Call) -> None:
        with self.lock:
            self.calls.append(call)

    def for_key(self, key: str, verb: str) -> list[Call]:
        with self.lock:
            return [call for call in self.calls if call.verb == verb and key in call.target]


# ---- the HTTP service: PUT, POST, DELETE and GET /customers/{key} ----


PAGES = 3
PAGE_SIZE = 2


def _page(path: str) -> bytes:
    """A list wrapped in an envelope, ``PAGE_SIZE`` customers at a time, the next page under ``paging.next``."""
    page = int(path.partition("page=")[2] or 1)
    items = [{"id": f"paged-{(page - 1) * PAGE_SIZE + n}", "name": f"Customer {page}.{n}"} for n in range(PAGE_SIZE)]
    next_page = f"/paged?page={page + 1}" if page < PAGES else None
    return json.dumps({"data": {"items": items}, "paging": {"next": next_page}}).encode()


def _http_handler(recorder: Recorder) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _handle(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            body = json.loads(raw) if raw else None
            recorder.record(Call(self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, body))
            key = self.path.rsplit("/", 1)[-1]
            status, payload = 204, b""
            with recorder.lock:
                if self.path.startswith("/paged"):
                    status, payload = 200, _page(self.path)
                elif self.command in ("PUT", "POST"):
                    recorder.stored[key] = body or {}
                elif self.command == "DELETE":
                    recorder.stored.pop(key, None)
                elif self.command == "GET":
                    if key in recorder.stored:
                        status, payload = 200, json.dumps(recorder.stored[key]).encode()
                    else:
                        status = 404
            self.send_response(status)
            if payload:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_PUT = do_POST = do_DELETE = do_GET = _handle

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture(scope="module")
def http_service() -> Iterator[tuple[str, Recorder]]:
    recorder = Recorder()
    server = ThreadingHTTPServer(("0.0.0.0", 0), _http_handler(recorder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://{HOST_ADDRESS}:{server.server_port}", recorder
    finally:
        server.shutdown()
        server.server_close()


# ---- the gRPC service: ledger.Customers/Put, Close and Get, described by a descriptor set, so no reflection ----


def _ledger_file() -> descriptor_pb2.FileDescriptorProto:
    string, message = descriptor_pb2.FieldDescriptorProto.TYPE_STRING, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
    file = descriptor_pb2.FileDescriptorProto(name="ledger.proto", package="ledger", syntax="proto3")

    def add(name: str, *fields: tuple[str, int, int, str]) -> None:
        proto = file.message_type.add(name=name)
        for field_name, number, field_type, type_name in fields:
            added = proto.field.add(
                name=field_name,
                number=number,
                type=field_type,
                label=descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL,
            )
            if type_name:
                added.type_name = type_name

    add("Customer", ("name", 1, string, ""))
    add("PutRequest", ("customer_id", 1, string, ""), ("customer", 2, message, ".ledger.Customer"))
    add("KeyRequest", ("customer_id", 1, string, ""))
    add("Ack")
    service = file.service.add(name="Customers")
    for method, request, response in (
        ("Put", "PutRequest", "Ack"),
        ("Close", "KeyRequest", "Ack"),
        ("Get", "KeyRequest", "Customer"),
    ):
        service.method.add(name=method, input_type=f".ledger.{request}", output_type=f".ledger.{response}")
    return file


def _ledger_descriptor_set() -> bytes:
    return descriptor_pb2.FileDescriptorSet(file=[_ledger_file()]).SerializeToString()


def _grpc_handler(recorder: Recorder) -> grpc.GenericRpcHandler:
    pool = descriptor_pool.DescriptorPool()
    pool.Add(_ledger_file())
    types = {
        name: message_factory.GetMessageClass(pool.FindMessageTypeByName(f"ledger.{name}"))
        for name in ("Customer", "PutRequest", "KeyRequest", "Ack")
    }

    def record(verb: str, key: str, context: grpc.ServicerContext, body: dict[str, Any] | None) -> None:
        metadata = {k.lower(): v for k, v in context.invocation_metadata()}
        recorder.record(Call(verb, key, metadata, body))

    def put(request: Any, context: grpc.ServicerContext) -> Any:
        body = {"name": request.customer.name}
        record("PUT", request.customer_id, context, body)
        with recorder.lock:
            recorder.stored[request.customer_id] = body
        return types["Ack"]()

    def close(request: Any, context: grpc.ServicerContext) -> Any:
        record("DELETE", request.customer_id, context, None)
        with recorder.lock:
            recorder.stored.pop(request.customer_id, None)
        return types["Ack"]()

    def get(request: Any, context: grpc.ServicerContext) -> Any:
        record("GET", request.customer_id, context, None)
        with recorder.lock:
            found = recorder.stored.get(request.customer_id)
        if found is None:
            context.abort(grpc.StatusCode.NOT_FOUND, "no such customer")
        return types["Customer"](name=found["name"])

    def unary(function: Callable[..., Any], request_type: str, response_type: str) -> grpc.RpcMethodHandler:
        return grpc.unary_unary_rpc_method_handler(
            function,
            request_deserializer=types[request_type].FromString,
            response_serializer=types[response_type].SerializeToString,
        )

    return grpc.method_handlers_generic_handler(
        "ledger.Customers",
        {
            "Put": unary(put, "PutRequest", "Ack"),
            "Close": unary(close, "KeyRequest", "Ack"),
            "Get": unary(get, "KeyRequest", "Customer"),
        },
    )


@pytest.fixture(scope="module")
def grpc_service() -> Iterator[tuple[str, Recorder]]:
    recorder = Recorder()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    server.add_generic_rpc_handlers((_grpc_handler(recorder),))
    port = server.add_insecure_port("0.0.0.0:0")
    server.start()
    try:
        yield f"http://{HOST_ADDRESS}:{port}", recorder
    finally:
        server.stop(None)


# ---- the events and read models ----


@event_type(id="it-sink-customer-renamed")
@dataclass
class CustomerRenamed:
    name: str


@event_type(id="it-sink-customer-removed")
@dataclass
class CustomerRemoved:
    reason: str = ""


def _configure_http(url: str) -> Callable[[ExternalServiceBuilder], object]:
    return lambda builder: (
        builder.http(url)
        .allow_writes()
        .http_upsert("PutCustomer", "PUT", "/customers/{key}")
        .http_remove("DeleteCustomer", "DELETE", "/customers/{key}")
        .http_read("GetCustomer", "GET", "/customers/{key}", lambda operation: operation.without_body())
    )


def _configure_http_post(url: str, *, idempotent: bool) -> Callable[[ExternalServiceBuilder], object]:
    # A POST is not idempotent unless the operation says the service honors the idempotency key.
    return lambda builder: (
        builder.http(url)
        .allow_writes()
        .http_post_upsert(
            "PostCustomer", "/customers/{key}", (lambda operation: operation.idempotent()) if idempotent else None
        )
        .http_get_read("GetCustomer", "/customers/{key}", lambda operation: operation.without_body())
    )


def _configure_grpc(url: str) -> Callable[[ExternalServiceBuilder], object]:
    return lambda builder: (
        builder.grpc(url)
        .with_grpc_descriptor_set(_ledger_descriptor_set())
        .allow_writes()
        .grpc_upsert(
            "PutCustomer",
            "ledger.Customers/Put",
            "customer_id",
            "customer",
            idempotency=ExternalServiceIdempotency.IDEMPOTENT,
        )
        .grpc_remove(
            "DeleteCustomer", "ledger.Customers/Close", "customer_id", idempotency=ExternalServiceIdempotency.IDEMPOTENT
        )
        .grpc_read("GetCustomer", "ledger.Customers/Get", "customer_id")
    )


@external_service_sink("HttpCustomers", upsert="PutCustomer", read="GetCustomer", remove="DeleteCustomer")
@read_model(id="it-http-projected-customer")
@dataclass
class HttpProjectedCustomer:
    name: str = ""


@projection(HttpProjectedCustomer, id="it-http-projected-customer-projection")
class HttpProjectedCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")
        builder.removed_with(CustomerRemoved)


@external_service_sink("HttpCustomers", upsert="PutCustomer", read="GetCustomer", remove="DeleteCustomer")
@read_model(id="it-http-reduced-customer")
@dataclass
class HttpReducedCustomer:
    name: str = ""


@reducer(HttpReducedCustomer, id="it-http-reduced-customer-reducer")
class HttpReducedCustomerReducer:
    def renamed(self, event: CustomerRenamed, current: HttpReducedCustomer | None) -> HttpReducedCustomer:
        return HttpReducedCustomer(event.name)

    def removed(self, event: CustomerRemoved, current: HttpReducedCustomer | None) -> HttpReducedCustomer | None:
        return None


@external_service_sink("GrpcCustomers", upsert="PutCustomer", read="GetCustomer", remove="DeleteCustomer")
@read_model(id="it-grpc-projected-customer")
@dataclass
class GrpcProjectedCustomer:
    name: str = ""


@projection(GrpcProjectedCustomer, id="it-grpc-projected-customer-projection")
class GrpcProjectedCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")
        builder.removed_with(CustomerRemoved)


@external_service_sink("GrpcCustomers", upsert="PutCustomer", read="GetCustomer", remove="DeleteCustomer")
@read_model(id="it-grpc-reduced-customer")
@dataclass
class GrpcReducedCustomer:
    name: str = ""


@reducer(GrpcReducedCustomer, id="it-grpc-reduced-customer-reducer")
class GrpcReducedCustomerReducer:
    def renamed(self, event: CustomerRenamed, current: GrpcReducedCustomer | None) -> GrpcReducedCustomer:
        return GrpcReducedCustomer(event.name)

    def removed(self, event: CustomerRemoved, current: GrpcReducedCustomer | None) -> GrpcReducedCustomer | None:
        return None


@external_service_sink(
    "HttpCustomers",
    upsert="PutCustomer",
    read="GetCustomer",
    remove="DeleteCustomer",
    replay=ExternalServiceReplay.DISALLOWED,
)
@read_model(id="it-http-not-replayable-customer")
@dataclass
class NotReplayableCustomer:
    name: str = ""


@projection(NotReplayableCustomer, id="it-http-not-replayable-customer-projection")
class NotReplayableCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")


@external_service_sink(
    "HttpCustomers", upsert="PutCustomer", read="GetCustomer", replay=ExternalServiceReplay.DISALLOWED
)
@read_model(id="it-http-not-replayable-reduced-customer")
@dataclass
class NotReplayableReducedCustomer:
    name: str = ""


@reducer(NotReplayableReducedCustomer, id="it-http-not-replayable-reduced-customer-reducer")
class NotReplayableReducedCustomerReducer:
    def renamed(
        self, event: CustomerRenamed, current: NotReplayableReducedCustomer | None
    ) -> NotReplayableReducedCustomer:
        return NotReplayableReducedCustomer(event.name)


@external_service_sink("HttpCustomers", upsert="PostCustomer", read="GetCustomer")
@read_model(id="it-post-derived-customer")
@dataclass
class PostDerivedCustomerSink:
    name: str = ""


@projection(PostDerivedCustomerSink, id="it-post-derived-customer-projection")
class PostDerivedCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")


@external_service_sink("HttpCustomers", upsert="PostCustomer", read="GetCustomer", replay=ExternalServiceReplay.ALLOWED)
@read_model(id="it-post-allowed-customer")
@dataclass
class PostAllowedCustomer:
    name: str = ""


@projection(PostAllowedCustomer, id="it-post-allowed-customer-projection")
class PostAllowedCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")


@external_service_sink("GrpcCustomers", upsert="PutCustomer", read="GetCustomer", replay=ExternalServiceReplay.ALLOWED)
@read_model(id="it-grpc-not-idempotent-customer")
@dataclass
class GrpcNotIdempotentCustomer:
    name: str = ""


@projection(GrpcNotIdempotentCustomer, id="it-grpc-not-idempotent-customer-projection")
class GrpcNotIdempotentCustomerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CustomerRenamed).set("name")


def _configure_grpc_not_idempotent(url: str) -> Callable[[ExternalServiceBuilder], object]:
    return lambda builder: (
        builder.grpc(url)
        .with_grpc_descriptor_set(_ledger_descriptor_set())
        .allow_writes()
        .grpc_upsert(
            "PutCustomer",
            "ledger.Customers/Put",
            "customer_id",
            "customer",
            idempotency=ExternalServiceIdempotency.NOT_IDEMPOTENT,
        )
        .grpc_read("GetCustomer", "ledger.Customers/Get", "customer_id")
    )


async def _eventually(read: Callable[[], T], accept: Callable[[T], bool], timeout: float = 30.0) -> T:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        value = read()
        if accept(value) or asyncio.get_running_loop().time() > deadline:
            return value
        await asyncio.sleep(0.2)


async def _processed(store: EventStore, observer_id: str, sequence_number: int) -> None:
    async def read() -> bool:
        return (await store.observers.get_state(observer_id)).next_event_sequence_number > sequence_number

    deadline = asyncio.get_running_loop().time() + 30
    while not await read():
        assert asyncio.get_running_loop().time() < deadline, f"{observer_id} did not process {sequence_number}"
        await asyncio.sleep(0.2)


async def _client(
    artifacts: list[type], services: dict[str, Callable[[ExternalServiceBuilder], object]]
) -> ChronicleClient:
    assert CONNECTION_STRING
    client = ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of(artifacts), external_services=services)
    await client.connect()
    return client


def _store_name() -> str:
    return f"python-it-sinks-{uuid.uuid4().hex[:12]}"


# ---- the specs ----


@pytest.mark.parametrize(
    ("transport", "artifacts", "observer_id"),
    [
        (
            "http",
            [CustomerRenamed, CustomerRemoved, HttpProjectedCustomerProjection],
            "it-http-projected-customer-projection",
        ),
        ("http", [CustomerRenamed, CustomerRemoved, HttpReducedCustomerReducer], "it-http-reduced-customer-reducer"),
        (
            "grpc",
            [CustomerRenamed, CustomerRemoved, GrpcProjectedCustomerProjection],
            "it-grpc-projected-customer-projection",
        ),
        ("grpc", [CustomerRenamed, CustomerRemoved, GrpcReducedCustomerReducer], "it-grpc-reduced-customer-reducer"),
    ],
    ids=["http-projection", "http-reducer", "grpc-projection", "grpc-reducer"],
)
async def test_a_read_model_is_upserted_read_back_and_removed_in_the_external_service(
    transport: str,
    artifacts: list[type],
    observer_id: str,
    request: pytest.FixtureRequest,
) -> None:
    url, recorder = request.getfixturevalue(f"{transport}_service")
    service = "HttpCustomers" if transport == "http" else "GrpcCustomers"
    configure = _configure_http(url) if transport == "http" else _configure_grpc(url)
    key = str(uuid.uuid4())
    client = await _client(artifacts, {service: configure})
    try:
        store = await client.get_event_store(_store_name())

        with correlation() as correlation_id:
            first = await store.event_log.append(key, CustomerRenamed("Ada"))
        first.raise_if_failed()
        await _processed(store, observer_id, first.sequence_number)

        (upsert,) = await _eventually(lambda: recorder.for_key(key, "PUT"), lambda calls: len(calls) == 1)
        assert upsert.body == {"name": "Ada"}
        # HTTP names the headers; gRPC sends the same names as call metadata.
        assert upsert.headers["idempotency-key"]
        assert upsert.headers["x-correlation-id"] == str(correlation_id)
        assert recorder.stored[key] == {"name": "Ada"}
        # The previous state is read back from the service before the write.
        assert recorder.for_key(key, "GET")

        # The same state again is not written: it equals what is read back from the service.
        reads = len(recorder.for_key(key, "GET"))
        unchanged = await store.event_log.append(key, CustomerRenamed("Ada"))
        unchanged.raise_if_failed()
        await _processed(store, observer_id, unchanged.sequence_number)
        assert len(recorder.for_key(key, "GET")) > reads
        assert len(recorder.for_key(key, "PUT")) == 1

        changed = await store.event_log.append(key, CustomerRenamed("Grace"))
        changed.raise_if_failed()
        await _processed(store, observer_id, changed.sequence_number)
        puts = await _eventually(lambda: recorder.for_key(key, "PUT"), lambda calls: len(calls) == 2)
        assert [call.body for call in puts] == [{"name": "Ada"}, {"name": "Grace"}]
        assert puts[0].headers["idempotency-key"] != puts[1].headers["idempotency-key"]

        removed = await store.event_log.append(key, CustomerRemoved("left"))
        removed.raise_if_failed()
        await _processed(store, observer_id, removed.sequence_number)
        (delete,) = await _eventually(lambda: recorder.for_key(key, "DELETE"), lambda calls: len(calls) == 1)
        assert delete.headers["idempotency-key"] and delete.headers["x-correlation-id"]
        assert key not in recorder.stored
    finally:
        await client.close()


@pytest.mark.parametrize(
    ("artifacts", "observer_id"),
    [
        ([CustomerRenamed, NotReplayableCustomerProjection], "it-http-not-replayable-customer-projection"),
        ([CustomerRenamed, NotReplayableReducedCustomerReducer], "it-http-not-replayable-reduced-customer-reducer"),
    ],
    ids=["projection", "reducer"],
)
async def test_replay_disallowed_makes_the_observer_not_replayable(
    artifacts: list[type], observer_id: str, http_service: tuple[str, Recorder]
) -> None:
    url, recorder = http_service
    key = str(uuid.uuid4())
    client = await _client(artifacts, {"HttpCustomers": _configure_http(url)})
    try:
        store = await client.get_event_store(_store_name())
        appended = await store.event_log.append(key, CustomerRenamed("Ada"))
        appended.raise_if_failed()
        await _processed(store, observer_id, appended.sequence_number)
        assert len(await _eventually(lambda: recorder.for_key(key, "PUT"), bool)) == 1

        assert not (await store.observers.get_state(observer_id)).is_replayable
        assert await store.observers.replay(observer_id) is None
        await asyncio.sleep(2)
        assert len(recorder.for_key(key, "PUT")) == 1
    finally:
        await client.close()


async def test_a_replayable_sink_leaves_the_observer_replayable(http_service: tuple[str, Recorder]) -> None:
    url, _ = http_service
    client = await _client(
        [CustomerRenamed, CustomerRemoved, HttpProjectedCustomerProjection], {"HttpCustomers": _configure_http(url)}
    )
    try:
        store = await client.get_event_store(_store_name())
        assert (await store.observers.get_state("it-http-projected-customer-projection")).is_replayable
        assert await store.observers.replay("it-http-projected-customer-projection") is not None
    finally:
        await client.close()


async def test_a_read_model_is_refused_until_its_external_service_is_registered() -> None:
    client = await _client([CustomerRenamed, CustomerRemoved, HttpProjectedCustomerProjection], {})
    try:
        with pytest.raises(grpc.aio.AioRpcError, match="no external service named 'HttpCustomers'"):
            await client.get_event_store(_store_name())
    finally:
        await client.close()


async def test_replay_allowed_over_a_post_that_is_not_idempotent_is_refused_with_the_kernel_message(
    http_service: tuple[str, Recorder],
) -> None:
    url, _ = http_service
    client = await _client(
        [CustomerRenamed, PostAllowedCustomerProjection],
        {"HttpCustomers": _configure_http_post(url, idempotent=False)},
    )
    try:
        with pytest.raises(grpc.aio.AioRpcError, match=r"replay is allowed.*'PostCustomer'.*not idempotent") as refused:
            await client.get_event_store(_store_name())
        assert refused.value.code() == grpc.StatusCode.FAILED_PRECONDITION
    finally:
        await client.close()


async def test_replay_allowed_over_a_grpc_write_stated_not_idempotent_is_refused(
    grpc_service: tuple[str, Recorder],
) -> None:
    url, _ = grpc_service
    client = await _client(
        [CustomerRenamed, GrpcNotIdempotentCustomerProjection], {"GrpcCustomers": _configure_grpc_not_idempotent(url)}
    )
    try:
        with pytest.raises(grpc.aio.AioRpcError, match=r"replay is allowed.*'PutCustomer'.*declared not idempotent"):
            await client.get_event_store(_store_name())
    finally:
        await client.close()


async def test_a_derived_replay_over_a_post_that_is_not_idempotent_makes_the_observer_not_replayable(
    http_service: tuple[str, Recorder],
) -> None:
    url, recorder = http_service
    key = str(uuid.uuid4())
    observer_id = "it-post-derived-customer-projection"
    client = await _client(
        [CustomerRenamed, PostDerivedCustomerProjection], {"HttpCustomers": _configure_http_post(url, idempotent=False)}
    )
    try:
        store = await client.get_event_store(_store_name())
        appended = await store.event_log.append(key, CustomerRenamed("Ada"))
        appended.raise_if_failed()
        await _processed(store, observer_id, appended.sequence_number)
        (post,) = await _eventually(lambda: recorder.for_key(key, "POST"), lambda calls: len(calls) == 1)
        assert post.body == {"name": "Ada"}

        assert not (await store.observers.get_state(observer_id)).is_replayable
        assert await store.observers.replay(observer_id) is None
    finally:
        await client.close()


async def test_a_post_stated_idempotent_leaves_a_derived_replay_replayable(http_service: tuple[str, Recorder]) -> None:
    url, _ = http_service
    observer_id = "it-post-derived-customer-projection"
    client = await _client(
        [CustomerRenamed, PostDerivedCustomerProjection], {"HttpCustomers": _configure_http_post(url, idempotent=True)}
    )
    try:
        store = await client.get_event_store(_store_name())
        assert (await store.observers.get_state(observer_id)).is_replayable
        assert await store.observers.replay(observer_id) is not None
    finally:
        await client.close()


# ---- stored secrets and captures ----


@event_type(id="CustomerPaged")
@dataclass
class CustomerPaged:
    name: str


async def test_a_stored_secret_is_sent_as_the_header_of_the_operation_and_never_returned(
    http_service: tuple[str, Recorder],
) -> None:
    url, recorder = http_service
    secret = f"secret-{uuid.uuid4().hex}"
    key = str(uuid.uuid4())
    store_name = _store_name()
    assert CONNECTION_STRING
    admin = ChronicleClient(CONNECTION_STRING, artifacts=Artifacts.of([]))
    await admin.connect()
    try:
        await (await admin.get_event_store(store_name)).secrets.set("orders-api-key", secret)
    finally:
        await admin.close()
    services: dict[str, Callable[[ExternalServiceBuilder], object]] = {
        "HttpCustomers": lambda builder: (
            builder.http(url)
            .allow_writes()
            .http_put_upsert(
                "PutCustomer",
                "/customers/{key}",
                lambda operation: operation.with_secret_header("X-Api-Key", "orders-api-key"),
            )
            .http_delete_remove("DeleteCustomer", "/customers/{key}")
            .http_get_read("GetCustomer", "/customers/{key}", lambda operation: operation.without_body())
        )
    }
    client = await _client([CustomerRenamed, CustomerRemoved, HttpProjectedCustomerProjection], services)
    try:
        store = await client.get_event_store(store_name)
        listed = await store.secrets.list()
        assert [(item.name, item.scope.value) for item in listed] == [("orders-api-key", "EventStore")]

        appended = await store.event_log.append(key, CustomerRenamed("Ada"))
        appended.raise_if_failed()
        await _processed(store, "it-http-projected-customer-projection", appended.sequence_number)

        (upsert,) = await _eventually(lambda: recorder.for_key(key, "PUT"), lambda calls: len(calls) == 1)
        assert upsert.headers["x-api-key"] == secret

        assert await store.secrets.remove("orders-api-key") is True
        assert await store.secrets.list() == []
    finally:
        await client.close()


async def test_a_paged_capture_follows_every_page_of_the_wrapped_list(http_service: tuple[str, Recorder]) -> None:
    url, recorder = http_service
    declaration = """
        capture PagedCustomers
          source api
            api Customers
            route /paged
            poll 1m
            response data.items
            paging url paging.next
            pages 10
          key id
          append CustomerPaged
            when added
            name = $.name
        """
    services: dict[str, Callable[[ExternalServiceBuilder], object]] = {"Customers": lambda builder: builder.http(url)}
    client = await _client([CustomerPaged], services)
    try:
        store = await client.get_event_store(_store_name())
        result = await store.captures.register(str(uuid.uuid4()), declaration)
        assert result.is_success, [str(message) for message in result.messages]

        async def sources() -> list[str]:
            events = await store.event_log.get_from(0)
            return sorted({event.context.event_source_id for event in events})

        expected = [f"paged-{n}" for n in range(PAGES * PAGE_SIZE)]
        deadline = asyncio.get_running_loop().time() + 30
        found = await sources()
        while found != expected and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.3)
            found = await sources()
        assert found == expected
        assert {call.target for call in recorder.calls if call.target.startswith("/paged")} >= {
            "/paged",
            "/paged?page=2",
            "/paged?page=3",
        }
    finally:
        await client.close()
