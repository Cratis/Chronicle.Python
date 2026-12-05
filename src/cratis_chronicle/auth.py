# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Propagation of the kernel's OAuth access token onto every gRPC call."""

from __future__ import annotations

import asyncio
from concurrent.futures import Future

import grpc

from .token_provider import OAuthTokenProvider

__all__ = ["BearerTokenPlugin"]


class BearerTokenPlugin(grpc.AuthMetadataPlugin):
    """Attaches ``authorization: Bearer <token>`` to every gRPC call.

    gRPC asks for call metadata on its own threads; the token comes from the :class:`OAuthTokenProvider` running on the
    client's event loop, so concurrent calls share one token request and the gRPC thread never blocks on it.
    """

    def __init__(self, provider: OAuthTokenProvider, loop: asyncio.AbstractEventLoop) -> None:
        self._provider = provider
        self._loop = loop

    def __call__(self, context: grpc.AuthMetadataContext, callback: grpc.AuthMetadataPluginCallback) -> None:
        try:
            future = asyncio.run_coroutine_threadsafe(self._provider.get_token(), self._loop)
        except RuntimeError as error:  # the loop is closed
            callback((), error)
            return

        def deliver(done: Future[str]) -> None:
            try:
                token = done.result()
            except BaseException as error:  # noqa: BLE001 - every failure must reach gRPC through the callback
                callback((), error if isinstance(error, Exception) else RuntimeError("cancelled"))
                return
            callback((("authorization", f"Bearer {token}"),), None)

        future.add_done_callback(deliver)
