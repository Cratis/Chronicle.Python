# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock
from uuid import UUID

import grpc
import pytest
from opentelemetry import baggage, trace
from opentelemetry import context as otel_context

from cratis_chronicle import correlation, parse_connection_string
from cratis_chronicle.connection import ChronicleConnection, OAuthTokenProvider


@pytest.fixture
async def channel(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[grpc.aio.Channel]:
    async def header_echo(_request: bytes, context: grpc.aio.ServicerContext) -> bytes:
        return b"\n".join(f"{key}={value}".encode() for key, value in context.invocation_metadata())

    async def stream_request(requests: AsyncIterator[bytes], context: grpc.aio.ServicerContext) -> bytes:
        async for request in requests:
            return await header_echo(request, context)
        raise AssertionError("expected a request")

    async def stream_response(request: bytes, context: grpc.aio.ServicerContext) -> AsyncIterator[bytes]:
        yield await header_echo(request, context)

    async def duplex(requests: AsyncIterator[bytes], context: grpc.aio.ServicerContext) -> AsyncIterator[bytes]:
        yield await stream_request(requests, context)

    server = grpc.aio.server()
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                "TelemetryTest",
                {
                    "unary_unary": grpc.unary_unary_rpc_method_handler(header_echo),
                    "unary_stream": grpc.unary_stream_rpc_method_handler(stream_response),
                    "stream_unary": grpc.stream_unary_rpc_method_handler(stream_request),
                    "stream_stream": grpc.stream_stream_rpc_method_handler(duplex),
                },
            ),
        )
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    # The loopback test replaces TLS and token acquisition, not gRPC or the channel's interceptors.
    monkeypatch.setattr(
        grpc.aio, "secure_channel", lambda target, _credentials, **kwargs: grpc.aio.insecure_channel(target, **kwargs)
    )
    monkeypatch.setattr(OAuthTokenProvider, "get_token", AsyncMock())
    connection = ChronicleConnection(
        parse_connection_string(f"chronicle://127.0.0.1:{port}/?skipTlsValidation=false"),
        keep_alive=False,
        skip_compatibility_check=True,
    )
    try:
        await connection.open()
        yield connection.channel
    finally:
        await connection.close()
        await server.stop(0)


@pytest.mark.parametrize("shape", ["unary_unary", "unary_stream", "stream_unary", "stream_stream"])
async def test_propagates_trace_and_only_scoped_correlation_baggage(channel: grpc.aio.Channel, shape: str) -> None:
    async def requests() -> AsyncIterator[bytes]:
        yield b"ping"

    span = trace.NonRecordingSpan(
        trace.SpanContext(
            trace_id=0x1234,
            span_id=0x5678,
            is_remote=True,
            trace_flags=trace.TraceFlags(trace.TraceFlags.SAMPLED),
            trace_state=trace.TraceState([("vendor", "value")]),
        )
    )
    token = otel_context.attach(baggage.set_baggage("tenant", "do-not-forward"))
    correlation_id = UUID(int=1)
    metadata = grpc.aio.Metadata(("traceparent", "stale"), ("baggage", "tenant=stale"), ("x-extra", "preserve"))
    try:
        with trace.use_span(span), correlation(correlation_id):
            call = getattr(channel, shape)(f"/TelemetryTest/{shape}")(
                requests() if shape.startswith("stream_") else b"ping", metadata=metadata, timeout=2
            )
            payload = [item async for item in call][0] if shape.endswith("_stream") else await call
            assert baggage.get_baggage("tenant") == "do-not-forward"
    finally:
        otel_context.detach(token)

    headers = [tuple(line.split("=", 1)) for line in payload.decode().splitlines()]
    assert [value for key, value in headers if key == "traceparent"] == [
        "00-00000000000000000000000000001234-0000000000005678-01"
    ]
    assert ("tracestate", "vendor=value") in headers
    assert [value for key, value in headers if key == "baggage"] == [f"cratis.correlation_id={correlation_id}"]
    assert ("x-extra", "preserve") in headers
    assert metadata["traceparent"] == "stale"
