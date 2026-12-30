# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""The write-only secret store: values the kernel keeps for an event store and uses on your behalf.

A secret is set by name and can never be read back, not even by the client that set it. An external service operation
refers to one by name (``with_secret_header``, ``with_secret_value``) and the kernel resolves it when it builds the
request::

    await event_store.secrets.set("orders-api-key", api_key)
    await event_store.secrets.set("orders-api-key", tenant_key, SecretScope.NAMESPACE)

    for secret in await event_store.secrets.list():
        print(secret.name, secret.scope)

    await event_store.secrets.remove("orders-api-key", SecretScope.NAMESPACE)

A namespace secret takes precedence over an event store secret, which takes precedence over a global one. Setting a
global secret needs an administrator. Storing a secret needs a kernel with the secret store.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from cratis_chronicle_contracts import secrets_pb2 as contracts
from cratis_chronicle_contracts import secrets_pb2_grpc

from ._wire import ensure_command_succeeded, ensure_query_succeeded
from .connection import ChronicleConnection

__all__ = ["SecretDescription", "SecretScope", "Secrets"]


class SecretScope(enum.Enum):
    """Where a secret lives, and so who sees it."""

    GLOBAL = "Global"
    """Visible to every event store. Only an administrator can set or remove it."""

    EVENT_STORE = "EventStore"
    """Visible to every namespace of the event store. This is the default."""

    NAMESPACE = "Namespace"
    """Visible to one namespace: the namespace of the event store object it is set through."""


_SCOPE_OF_WIRE = {
    contracts.Global: SecretScope.GLOBAL,
    contracts.EventStore: SecretScope.EVENT_STORE,
    contracts.Namespace: SecretScope.NAMESPACE,
}


@dataclass(frozen=True, slots=True)
class SecretDescription:
    """What the kernel says about a stored secret. There is no value: a secret cannot be read back."""

    name: str
    scope: SecretScope
    namespace: str
    modified: str
    """When the secret was last set, as the ISO 8601 text the kernel returned."""


class Secrets:
    """Sets, removes and lists the secrets of an event store."""

    def __init__(self, connection: ChronicleConnection, event_store: str, namespace: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace

    def _stub(self) -> secrets_pb2_grpc.SecretsStub:
        return self._connection.stub(secrets_pb2_grpc.SecretsStub)

    async def set(self, name: str, value: str, scope: SecretScope = SecretScope.EVENT_STORE) -> None:
        """Store ``value`` under ``name`` in ``scope``, replacing what was there.

        The name is 1 to 200 characters of letters, digits, space and ``_ . - @ :``. ``SecretScope.NAMESPACE`` is the
        namespace of this event store object. Raises :class:`~cratis_chronicle.ChronicleCommandError` when the kernel
        refuses, which never repeats the value.
        """
        if scope is SecretScope.GLOBAL:
            result = await self._stub().SetGlobalSecret(contracts.SetGlobalSecretRequest(Name=name, Value=value))
        else:
            result = await self._stub().SetSecret(
                contracts.SetSecretRequest(
                    EventStore=self._event_store, Namespace=self._namespace_of(scope), Name=name, Value=value
                )
            )
        ensure_command_succeeded(result, f"set the secret '{name}'")

    async def remove(self, name: str, scope: SecretScope = SecretScope.EVENT_STORE) -> bool:
        """Remove the secret ``name`` of ``scope``. ``True`` when it existed."""
        if scope is SecretScope.GLOBAL:
            result = await self._stub().RemoveGlobalSecret(contracts.RemoveGlobalSecretRequest(Name=name))
        else:
            result = await self._stub().RemoveSecret(
                contracts.RemoveSecretRequest(
                    EventStore=self._event_store, Namespace=self._namespace_of(scope), Name=name
                )
            )
        ensure_command_succeeded(result, f"remove the secret '{name}'")
        return bool(result.Response)

    async def list(self) -> list[SecretDescription]:
        """The secrets this event store sees: names and scopes only, never values."""
        result = await self._stub().AllSecrets(contracts.AllSecretsRequest(EventStore=self._event_store))
        ensure_query_succeeded(result, "list the secrets")
        return [
            SecretDescription(
                name=item.Name,
                scope=_SCOPE_OF_WIRE.get(item.Scope, SecretScope.EVENT_STORE),
                namespace=item.Namespace,
                modified=item.Modified.Value,
            )
            for item in result.Data
        ]

    def _namespace_of(self, scope: SecretScope) -> str:
        return self._namespace if scope is SecretScope.NAMESPACE else ""
