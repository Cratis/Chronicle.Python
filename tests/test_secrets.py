# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""The secret store is write-only: a client sets, removes and lists, and a value never comes back."""

from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import secrets_pb2 as contracts

from cratis_chronicle import ChronicleCommandError, SecretScope
from cratis_chronicle.secrets import Secrets

AUTHORIZED = {"IsAuthorized": True}
VALUE = "the-secret-value-1234"


def _kernel() -> tuple[Secrets, Mock]:
    stub = Mock()
    stub.SetSecret = AsyncMock(return_value=contracts.CommandResult(**AUTHORIZED))
    stub.SetGlobalSecret = AsyncMock(return_value=contracts.CommandResult(**AUTHORIZED))
    stub.RemoveSecret = AsyncMock(return_value=contracts.CommandResult_Boolean(**AUTHORIZED, Response=True))
    stub.RemoveGlobalSecret = AsyncMock(return_value=contracts.CommandResult_Boolean(**AUTHORIZED, Response=False))
    stub.AllSecrets = AsyncMock(
        return_value=contracts.QueryResult_IEnumerable_SecretInformationResponse(
            **AUTHORIZED,
            Data=[
                contracts.SecretInformationResponse(Name="a", Scope=contracts.Global),
                contracts.SecretInformationResponse(Name="b", Scope=contracts.EventStore),
                contracts.SecretInformationResponse(
                    Name="c",
                    Scope=contracts.Namespace,
                    Namespace="tenant-1",
                    Modified=contracts.SerializableDateTimeOffset(Value="2026-01-01T00:00:00Z"),
                ),
            ],
        )
    )
    connection = Mock()
    connection.stub = Mock(return_value=stub)
    return Secrets(connection, "my-store", "tenant-1"), stub


async def test_a_secret_is_set_in_the_event_store_scope_by_default() -> None:
    secrets, stub = _kernel()

    await secrets.set("orders-api-key", VALUE)

    request = stub.SetSecret.await_args.args[0]
    assert (request.EventStore, request.Namespace, request.Name, request.Value) == (
        "my-store",
        "",
        "orders-api-key",
        VALUE,
    )


async def test_a_namespace_secret_is_set_for_the_namespace_of_the_event_store_object() -> None:
    secrets, stub = _kernel()

    await secrets.set("orders-api-key", VALUE, SecretScope.NAMESPACE)

    assert stub.SetSecret.await_args.args[0].Namespace == "tenant-1"


async def test_a_global_secret_uses_the_global_operation_without_an_event_store() -> None:
    secrets, stub = _kernel()

    await secrets.set("shared", VALUE, SecretScope.GLOBAL)

    request = stub.SetGlobalSecret.await_args.args[0]
    assert (request.Name, request.Value) == ("shared", VALUE)
    stub.SetSecret.assert_not_awaited()


async def test_removing_says_whether_the_secret_existed() -> None:
    secrets, stub = _kernel()

    assert await secrets.remove("a", SecretScope.NAMESPACE) is True
    assert stub.RemoveSecret.await_args.args[0].Namespace == "tenant-1"
    assert await secrets.remove("a", SecretScope.GLOBAL) is False
    assert stub.RemoveGlobalSecret.await_args.args[0].Name == "a"


async def test_listing_returns_names_and_scopes_and_no_value() -> None:
    secrets, _ = _kernel()

    listed = await secrets.list()

    assert [(item.name, item.scope, item.namespace) for item in listed] == [
        ("a", SecretScope.GLOBAL, ""),
        ("b", SecretScope.EVENT_STORE, ""),
        ("c", SecretScope.NAMESPACE, "tenant-1"),
    ]
    assert listed[2].modified == "2026-01-01T00:00:00Z"
    assert not any(hasattr(item, "value") for item in listed)


async def test_a_refusal_is_raised_and_does_not_repeat_the_value() -> None:
    secrets, stub = _kernel()
    stub.SetSecret.return_value = contracts.CommandResult(**AUTHORIZED, ExceptionMessages=["The name is not valid."])

    with pytest.raises(ChronicleCommandError) as raised:
        await secrets.set("bad/name", VALUE)

    assert VALUE not in str(raised.value)
    assert "bad/name" in str(raised.value)


async def test_an_unauthorized_set_is_raised() -> None:
    secrets, stub = _kernel()
    stub.SetGlobalSecret.return_value = contracts.CommandResult(IsAuthorized=False, AuthorizationFailureReason="nope")

    with pytest.raises(ChronicleCommandError, match="nope"):
        await secrets.set("shared", VALUE, SecretScope.GLOBAL)
