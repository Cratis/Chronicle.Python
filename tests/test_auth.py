# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from cratis_chronicle.auth import AccessToken, TokenProvider


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _provider(clock: _Clock) -> tuple[TokenProvider, list[str]]:
    fetched: list[str] = []

    def fetch() -> AccessToken:
        fetched.append(f"token-{len(fetched) + 1}")
        return AccessToken(fetched[-1], clock() + 300)

    return TokenProvider("https://localhost:35000/connect/token", "id", "secret", clock=clock, fetch=fetch), fetched


def test_a_token_is_reused_until_shortly_before_it_expires() -> None:
    clock = _Clock()
    provider, fetched = _provider(clock)

    first = provider.get_token()
    clock.now = 269
    second = provider.get_token()
    clock.now = 271
    third = provider.get_token()

    assert (first, second, third) == ("token-1", "token-1", "token-2")
    assert len(fetched) == 2


def test_an_invalidated_token_is_fetched_again() -> None:
    clock = _Clock()
    provider, _ = _provider(clock)
    provider.get_token()

    provider.invalidate()

    assert provider.get_token() == "token-2"


def test_the_secret_never_appears_in_representations() -> None:
    provider, _ = _provider(_Clock())

    assert "secret" not in repr(provider)
    assert "token" not in repr(AccessToken("token-value", 1.0)).replace("AccessToken", "")
