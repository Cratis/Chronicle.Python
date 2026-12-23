# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Retry only explicitly opted-in, side-effect-free read model RPCs."""

from __future__ import annotations

from asyncio import sleep
from collections.abc import Awaitable, Callable
from random import uniform
from typing import TypeVar

import grpc

from .connection import ChronicleConnection

_Request = TypeVar("_Request")
_Response = TypeVar("_Response")
_MAX_ATTEMPTS = 5
_MAX_BACKOFF = 10.0
_MAX_TOTAL_WAIT = 10.0


def _retry_after(error: grpc.aio.AioRpcError) -> float | None:
    for key, value in error.trailing_metadata() or ():
        if key == "retry-after":
            # The read trailer is an ASCII decimal integer, unlike registration's legacy float parser.
            return float(value) if isinstance(value, str) and value.isascii() and value.isdecimal() else None
    return None


async def _retry_read(
    connection: ChronicleConnection, rpc: Callable[[_Request], Awaitable[_Response]], request: _Request
) -> _Response:
    channel = connection._channel
    backoff = 1.0
    remaining = _MAX_TOTAL_WAIT
    for _ in range(_MAX_ATTEMPTS - 1):
        try:
            return await rpc(request)
        except grpc.aio.AioRpcError as error:
            if error.code() != grpc.StatusCode.UNAVAILABLE:
                raise
            retry_after = _retry_after(error)
            delay = backoff if retry_after is None else retry_after
            # Reads have no RPC deadline. Only the time budgeted for retry sleeps is capped.
            if delay > remaining:
                raise
            # Jitter must not decide whether the delay fits the budget.
            jitter = uniform(0.8, 1.2) if retry_after is None else uniform(1.0, 1.2)
            delay = min(delay * jitter, remaining)
            await sleep(delay)
            if connection._channel is not channel:
                # The connection was closed during the wait, and the call belongs to the closed channel.
                raise
            remaining -= delay
            backoff = min(backoff * 1.5, _MAX_BACKOFF)
    return await rpc(request)
