# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Propagate the caller's trace context on each outgoing gRPC call."""

from __future__ import annotations

from collections.abc import AsyncIterable, Awaitable, Callable, Iterable
from typing import TypeVar

import grpc
from opentelemetry import baggage, context, propagate

from ._telemetry import telemetry_correlation_id
from .telemetry import WellKnownTelemetryNames as names

_Request = TypeVar("_Request")
_Response = TypeVar("_Response")


def _with_trace_context(details: grpc.aio.ClientCallDetails) -> grpc.aio.ClientCallDetails:
    correlation_id = telemetry_correlation_id()
    outgoing = baggage.clear(context.get_current())
    if correlation_id is not None:
        outgoing = baggage.set_baggage(names.CORRELATION_ID, correlation_id, context=outgoing)
    headers: dict[str, str] = {}
    propagate.inject(headers, context=outgoing)
    original = details.metadata or grpc.aio.Metadata()
    if not headers and not any(key == "baggage" for key, _ in original):
        return details
    replaced = {"baggage", *headers}
    if "traceparent" in headers:
        replaced.add("tracestate")
    metadata = grpc.aio.Metadata(*((key, value) for key, value in original if key not in replaced), *headers.items())
    return grpc.aio.ClientCallDetails(
        details.method, details.timeout, metadata, details.credentials, details.wait_for_ready
    )


# grpc.aio registers each interceptor under the first matching RPC shape, so each needs its own instance.
class _UnaryUnary(grpc.aio.UnaryUnaryClientInterceptor):
    async def intercept_unary_unary(
        self,
        continuation: Callable[
            [grpc.aio.ClientCallDetails, _Request], Awaitable[grpc.aio.UnaryUnaryCall[_Request, _Response]]
        ],
        client_call_details: grpc.aio.ClientCallDetails,
        request: _Request,
    ) -> grpc.aio.UnaryUnaryCall[_Request, _Response]:
        return await continuation(_with_trace_context(client_call_details), request)


class _UnaryStream(grpc.aio.UnaryStreamClientInterceptor):
    async def intercept_unary_stream(
        self,
        continuation: Callable[
            [grpc.aio.ClientCallDetails, _Request], Awaitable[grpc.aio.UnaryStreamCall[_Request, _Response]]
        ],
        client_call_details: grpc.aio.ClientCallDetails,
        request: _Request,
    ) -> grpc.aio.UnaryStreamCall[_Request, _Response]:
        return await continuation(_with_trace_context(client_call_details), request)


class _StreamUnary(grpc.aio.StreamUnaryClientInterceptor):
    async def intercept_stream_unary(
        self,
        continuation: Callable[
            [grpc.aio.ClientCallDetails, AsyncIterable[_Request] | Iterable[_Request]],
            Awaitable[grpc.aio.StreamUnaryCall[_Request, _Response]],
        ],
        client_call_details: grpc.aio.ClientCallDetails,
        request_iterator: AsyncIterable[_Request] | Iterable[_Request],
    ) -> grpc.aio.StreamUnaryCall[_Request, _Response]:
        return await continuation(_with_trace_context(client_call_details), request_iterator)


class _StreamStream(grpc.aio.StreamStreamClientInterceptor):
    async def intercept_stream_stream(
        self,
        continuation: Callable[
            [grpc.aio.ClientCallDetails, AsyncIterable[_Request] | Iterable[_Request]],
            Awaitable[grpc.aio.StreamStreamCall[_Request, _Response]],
        ],
        client_call_details: grpc.aio.ClientCallDetails,
        request_iterator: AsyncIterable[_Request] | Iterable[_Request],
    ) -> grpc.aio.StreamStreamCall[_Request, _Response]:
        return await continuation(_with_trace_context(client_call_details), request_iterator)


def trace_context_interceptors() -> tuple[grpc.aio.ClientInterceptor, ...]:
    return _UnaryUnary(), _UnaryStream(), _StreamUnary(), _StreamStream()
