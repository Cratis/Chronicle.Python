# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""What reactors and reducers share: handler discovery and keeping an observation stream established."""

from __future__ import annotations

import asyncio
import inspect
import logging
import random
import traceback
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar, get_type_hints

import grpc

from .connection import ConnectionLifecycle
from .errors import InvalidArtifactError
from .events import EventContext, event_type_of, is_event_type

__all__ = ["HandlerMethod", "PartitionOutcome", "discover_handlers", "keep_observing"]

_LOGGER = logging.getLogger("cratis_chronicle")
EVENT_SOURCE_ID_KEY = "$eventSourceId"
"""The key expression that partitions an observer by event source id."""

TRequest = TypeVar("TRequest")
TResponse = TypeVar("TResponse")


@dataclass(frozen=True, slots=True)
class HandlerMethod:
    """A method of a reactor or reducer that handles one event type."""

    name: str
    event_class: type
    parameters: tuple[str, ...]
    """What the method takes after the event, by role: ``"context"``, ``"read_model"``."""
    is_async: bool


def discover_handlers(cls: type, *, read_model: type | None = None) -> dict[str, HandlerMethod]:
    """Find the handler methods of an observer class, keyed by event type id.

    A handler is a public method whose first parameter is annotated with an event type. The remaining parameters are
    recognized by annotation: :class:`EventContext` receives the event context, and ``read_model`` (for reducers)
    the current state.
    """
    handlers: dict[str, HandlerMethod] = {}
    for name, function in inspect.getmembers(cls, inspect.isfunction):
        if name.startswith("_"):
            continue
        try:
            hints = get_type_hints(function)
        except Exception:  # noqa: BLE001 - a method whose hints cannot resolve is not a handler
            continue
        parameters = list(inspect.signature(function).parameters.values())[1:]
        if not parameters or not is_event_type(hints.get(parameters[0].name)):
            continue
        event_class = hints[parameters[0].name]
        roles = []
        for parameter in parameters[1:]:
            hint = _strip_optional(hints.get(parameter.name))
            if hint is EventContext:
                roles.append("context")
            elif read_model is not None and hint is read_model:
                roles.append("read_model")
            else:
                raise InvalidArtifactError(
                    f"'{cls.__qualname__}.{name}' takes '{parameter.name}', which is neither the EventContext"
                    + (f" nor the read model '{read_model.__qualname__}'" if read_model else "")
                )
        event_type_id = event_type_of(event_class).id
        if event_type_id in handlers:
            raise InvalidArtifactError(f"'{event_type_id}' is handled by more than one method of '{cls.__qualname__}'")
        handlers[event_type_id] = HandlerMethod(name, event_class, tuple(roles), inspect.iscoroutinefunction(function))
    if not handlers:
        raise InvalidArtifactError(f"'{cls.__qualname__}' has no methods that handle an event type")
    return handlers


def _strip_optional(hint: Any) -> Any:
    arguments = getattr(hint, "__args__", None)
    if arguments and type(None) in arguments:
        remaining = [argument for argument in arguments if argument is not type(None)]
        if len(remaining) == 1:
            return remaining[0]
    return hint


async def invoke_handler(
    instance: object, handler: HandlerMethod, event: object, context: EventContext, read_model: Any = None
) -> Any:
    arguments = [read_model if role == "read_model" else context for role in handler.parameters]
    result = getattr(instance, handler.name)(event, *arguments)
    if handler.is_async or inspect.isawaitable(result):
        result = await result
    return result


@dataclass(frozen=True, slots=True)
class PartitionOutcome:
    """How a partition of a delivery was handled."""

    partition: str
    succeeded: bool
    last_successful_observation: int
    messages: tuple[str, ...] = ()
    stack_trace: str = ""
    read_model_state: str | None = None

    @staticmethod
    def failure(partition: str, last_successful_observation: int, error: BaseException) -> PartitionOutcome:
        return PartitionOutcome(
            partition,
            False,
            last_successful_observation,
            (str(error) or type(error).__name__,),
            "".join(traceback.format_exception(type(error), error, error.__traceback__)),
        )


NONE_OBSERVED = 2**64 - 1


class _Requests(Generic[TRequest]):
    """The request side of a bidirectional stream: an async iterator fed through a queue."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[TRequest | None] = asyncio.Queue()

    def send(self, message: TRequest) -> None:
        self._queue.put_nowait(message)

    def close(self) -> None:
        self._queue.put_nowait(None)

    async def __aiter__(self) -> AsyncIterator[TRequest]:
        while True:
            message = await self._queue.get()
            if message is None:
                return
            yield message


Open = Callable[[AsyncIterator[TRequest]], Any]
Handle = Callable[[TResponse], Awaitable[TRequest | None]]


async def _observe_once(
    open_stream: Open[TRequest], registration: TRequest, handle: Handle[TResponse, TRequest]
) -> None:
    requests: _Requests[TRequest] = _Requests()
    requests.send(registration)
    call = open_stream(requests.__aiter__())
    try:
        async for message in call:
            answer = await handle(message)
            if answer is not None:
                requests.send(answer)
    finally:
        requests.close()
        call.cancel()


async def keep_observing(
    name: str,
    lifecycle: ConnectionLifecycle,
    open_stream: Open[TRequest],
    registration_for: Callable[[str], TRequest],
    handle: Handle[TResponse, TRequest],
) -> None:
    """Keep an observation stream established for as long as the client runs.

    The kernel keys every subscription by connection id and drops it when the session is lost, so the stream is
    re-established, with the registration, under every new connection. A stream that ends or fails is re-established
    after a jittered backoff.
    """
    failures = 0
    while True:
        connection_id = await lifecycle.wait_connected()
        observe = asyncio.ensure_future(_observe_once(open_stream, registration_for(connection_id), handle))
        changed = asyncio.ensure_future(lifecycle.wait_changed_from(connection_id))
        try:
            await asyncio.wait({observe, changed}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            changed.cancel()
            if not observe.done():
                observe.cancel()
        if changed.done() and not changed.cancelled():
            await asyncio.gather(observe, return_exceptions=True)
            failures = 0
            continue
        error = observe.exception() if not observe.cancelled() else None
        if isinstance(error, grpc.aio.AioRpcError) and error.code() == grpc.StatusCode.NOT_FOUND:
            # The kernel no longer knows this connection; only a new session can recover.
            lifecycle.request_reconnect(connection_id)
        if error is not None:
            _LOGGER.warning("Observation '%s' failed: %s", name, error)
        failures += 1
        ceiling = min(2.0 ** min(failures, 5), 30.0)
        await asyncio.sleep(ceiling / 2 + random.uniform(0, ceiling / 2))  # noqa: S311 - jitter, not security
