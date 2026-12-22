# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Retry only explicitly opted-in, side-effect-free read model RPCs."""

from __future__ import annotations

from asyncio import sleep
from collections.abc import Awaitable, Callable
from random import uniform
from typing import TypeVar

import grpc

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


async def _retry_read(rpc: Callable[[_Request], Awaitable[_Response]], request: _Request) -> _Response:
    backoff = 1.0
    waited = 0.0
    for _ in range(_MAX_ATTEMPTS - 1):
        try:
            return await rpc(request)
        except grpc.aio.AioRpcError as error:
            if error.code() != grpc.StatusCode.UNAVAILABLE:
                raise
            retry_after = _retry_after(error)
            delay = backoff * uniform(0.8, 1.2) if retry_after is None else retry_after * uniform(1.0, 1.2)
            # Reads have no RPC deadline. Only the time budgeted for retry sleeps is capped.
            if waited + delay > _MAX_TOTAL_WAIT:
                raise
            await sleep(delay)
            waited += delay
            backoff = min(backoff * 1.5, _MAX_BACKOFF)
    return await rpc(request)
