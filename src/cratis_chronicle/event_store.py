# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""An event store and namespace: the entry point to everything that reads and writes events."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cratis_chronicle_contracts import eventstores_pb2, eventstores_pb2_grpc, namespaces_pb2, namespaces_pb2_grpc

from ._wire import ensure_command_succeeded
from .artifacts import Artifacts, InstanceFactory
from .branches import NAMESPACE_SEPARATOR, Branches, is_branch_namespace, reactor_runs_in_branch
from .captures import Captures
from .connection import ChronicleConnection
from .constraints import Constraints
from .event_sequences import EventLog, EventSequence
from .event_sources import EventSources, event_source_definition_of, validate_definitions
from .event_types import EventTypes
from .external_services import ExternalServices
from .observers import Observers
from .patterns import Patterns
from .projections import Projections, projection_descriptor_of
from .reactors import Reactors
from .read_models import ReadModels
from .reducers import Reducers
from .secrets import Secrets

if TYPE_CHECKING:
    from .branches import ScopeOpener

__all__ = ["DEFAULT_NAMESPACE", "EventStore"]

DEFAULT_NAMESPACE = "Default"


def _projection_artifact(cls: type, create: InstanceFactory) -> object:
    # A model-bound read model describes its projection on the class itself; there is no instance to create.
    descriptor = projection_descriptor_of(cls)
    return cls if descriptor is not None and descriptor.define is not None else create(cls)


class EventStore:
    """One event store and namespace. Get it from :meth:`cratis_chronicle.ChronicleClient.get_event_store`.

    The event store of a rehearsal or branch, from :attr:`branches`, is addressed by the namespace the kernel keeps it
    as. ``branch`` is the name of the branch it is the event store of, which decides the reactors that run in it.
    """

    def __init__(
        self,
        connection: ChronicleConnection,
        name: str,
        namespace: str = DEFAULT_NAMESPACE,
        *,
        registrant: str = "",
        open_scope: ScopeOpener | None = None,
        branch: str | None = None,
        propose_declared_defaults: bool = False,
    ) -> None:
        self.name = name
        self.namespace = namespace
        self.branch = branch
        self._connection = connection
        self.branches = Branches(connection, name, namespace, open_scope)
        self.event_types = EventTypes(connection, name, propose_declared_defaults=propose_declared_defaults)
        self.event_sources = EventSources(connection, name)
        self.read_models = ReadModels(connection, name, namespace, event_types=self.event_types)
        self.reactors = Reactors(connection, self.event_types, name, namespace)
        self.reducers = Reducers(connection, self.event_types, self.read_models, name, namespace)
        self.projections = Projections(connection, self.read_models, name, registrant)
        self.observers = Observers(connection, name, namespace)
        self.patterns = Patterns(connection, name, namespace)
        self.constraints = Constraints(connection, name)
        self.external_services = ExternalServices(connection, name)
        self.captures = Captures(connection, name, namespace)
        self.secrets = Secrets(connection, name, namespace)
        self.event_log = EventLog(
            connection, self.event_types, name, namespace, event_sources=self.event_sources, branches=self.branches
        )

    def __repr__(self) -> str:
        return f"EventStore(name='{self.name}', namespace='{self.namespace}')"

    def get_event_sequence(self, event_sequence_id: str) -> EventSequence:
        """An event sequence of this event store, by id."""
        return EventSequence(
            self._connection,
            self.event_types,
            self.name,
            self.namespace,
            event_sequence_id,
            event_sources=self.event_sources,
        )

    async def ensure(self) -> None:
        """Make sure the event store and namespace exist on the kernel."""
        result = await self._connection.stub(eventstores_pb2_grpc.EventStoresStub).EnsureEventStore(
            eventstores_pb2.EnsureEventStoreRequest(Name=self.name)
        )
        ensure_command_succeeded(result, f"ensure the event store '{self.name}'")
        if NAMESPACE_SEPARATOR in self.namespace:
            # A rehearsal or branch: the kernel keeps it as part of the namespace it was started in.
            return
        result = await self._connection.stub(namespaces_pb2_grpc.NamespacesStub).EnsureNamespace(
            namespaces_pb2.EnsureNamespaceRequest(EventStore=self.name, Namespace=self.namespace)
        )
        ensure_command_succeeded(result, f"ensure the namespace '{self.namespace}'")

    async def register(self, artifacts: Artifacts) -> None:
        """Register artifacts with the kernel and start the reactors and reducers among them.

        Event types go first, since everything else refers to them; observers start last.
        """
        sources = validate_definitions(event_source_definition_of(source) for source in artifacts.event_sources)
        create = artifacts.instance_factory
        await self.event_types.register(*artifacts.event_types, migrations=map(create, artifacts.migrations))
        await self.event_sources.register(*sources)
        if artifacts.constraints:
            await self.constraints.register(*(create(cls) for cls in artifacts.constraints))
        if artifacts.projections:
            await self.projections.register(*(_projection_artifact(cls, create) for cls in artifacts.projections))
        for cls in artifacts.reducers:
            await self.reducers.register(create(cls))
        for cls in artifacts.reactors:
            if self._runs_here(cls):
                await self.reactors.register(create(cls))
        # A capture appends events the moment it starts, so it goes behind every observer that should see them.
        await self.captures.register_discovered(artifacts.captures)

    def _runs_here(self, reactor: type) -> bool:
        # A branch is for trying things out without effects: only reactors opted in for the branch name run in it.
        if not is_branch_namespace(self.namespace):
            return True
        return self.branch is not None and reactor_runs_in_branch(reactor, self.branch)

    async def stop(self) -> None:
        """Stop the reactors, reducers, and read model streams of this event store."""
        self.read_models._stop_streams()
        await self.reactors.stop()
        await self.reducers.stop()
