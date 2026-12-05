# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
import threading
from typing import Any

from cratis_chronicle import ChronicleConnectionOptions, OAuthTokenProvider, TokenAuthorizationError
from cratis_chronicle.auth import BearerTokenPlugin
from cratis_chronicle.http_transport import HttpResponse


class _Transport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response

    async def post_form(self, url: str, form: Any) -> HttpResponse:
        return self.response


def _plugin(response: HttpResponse) -> BearerTokenPlugin:
    options = ChronicleConnectionOptions(host="localhost", client_id="id", client_secret="secret")
    return BearerTokenPlugin(OAuthTokenProvider(options, _Transport(response)), asyncio.get_running_loop())


async def _metadata_from_a_grpc_thread(plugin: BearerTokenPlugin) -> tuple[Any, BaseException | None]:
    received: asyncio.Future[tuple[Any, BaseException | None]] = asyncio.get_running_loop().create_future()
    loop = asyncio.get_running_loop()

    def callback(metadata: Any, error: BaseException | None) -> None:
        loop.call_soon_threadsafe(received.set_result, (metadata, error))

    threading.Thread(target=plugin, args=(None, callback)).start()
    return await asyncio.wait_for(received, 5)


async def test_a_call_carries_the_providers_token_as_a_bearer_header() -> None:
    plugin = _plugin(HttpResponse(200, b'{"access_token": "the-token", "expires_in": 300}'))

    metadata, error = await _metadata_from_a_grpc_thread(plugin)

    assert error is None
    assert metadata == (("authorization", "Bearer the-token"),)


async def test_a_rejected_token_request_fails_the_call_instead_of_sending_it() -> None:
    plugin = _plugin(HttpResponse(401, b'{"error": "invalid_client"}'))

    metadata, error = await _metadata_from_a_grpc_thread(plugin)

    assert metadata == ()
    assert isinstance(error, TokenAuthorizationError)
