# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Registration of event types with the kernel."""

from __future__ import annotations

from collections.abc import Iterable

from cratis_chronicle_contracts import eventtypes_pb2, eventtypes_pb2_grpc

from ._wire import ensure_command_succeeded
from .connection import ChronicleConnection
from .errors import InvalidArtifactError
from .events import EventType, event_type_of
from .migrations import _Migration, _migration_json, _migration_of
from .schemas import _event_schema, json_schema_text

__all__ = ["EventTypes"]


class EventTypes:
    """The event types known to an event store, and their registration with the kernel.

    ``propose_declared_defaults`` sends the defaults declared on event dataclasses with every registration.
    """

    def __init__(
        self, connection: ChronicleConnection, event_store: str, *, propose_declared_defaults: bool = False
    ) -> None:
        self._connection = connection
        self._event_store = event_store
        self._propose_declared_defaults = propose_declared_defaults
        self._by_id: dict[str, type] = {}
        self._fallback_by_id: dict[str, type] = {}

    def type_for(self, event_type_id: str) -> type | None:
        """The class registered for an event type id, if any."""
        return self._by_id.get(event_type_id) or self._fallback_by_id.get(event_type_id)

    def remember(self, classes: Iterable[type]) -> None:
        """Know ``classes`` for deserialization without registering them with the kernel."""
        for cls in classes:
            self._by_id[event_type_of(cls).id] = cls

    def remember_as_fallback(self, classes: Iterable[type]) -> None:
        """Know ``classes`` for deserialization only where no registered or remembered class exists for their id."""
        for cls in classes:
            self._fallback_by_id.setdefault(event_type_of(cls).id, cls)

    async def register(self, *classes: type, migrations: Iterable[object] = ()) -> None:
        """Register event classes with their schemas and the supplied decorated migration instances.

        Both generations a migration connects must be registered in this registration for its event type,
        otherwise the registration is refused.
        """
        by_id: dict[str, list[tuple[EventType, type]]] = {}
        for cls in classes:
            descriptor = event_type_of(cls)
            by_id.setdefault(descriptor.id, []).append((descriptor, cls))
        migrations_by_id = _group_migrations(migrations, by_id)
        if not by_id:
            return

        registrations = []
        for event_id, entries in by_id.items():
            entries.sort(key=lambda entry: entry[0].generation)
            latest, latest_class = entries[-1]
            generations = []
            for descriptor, cls in entries:
                schema, defaults = (
                    _event_schema(cls) if self._propose_declared_defaults else (json_schema_text(cls), {})
                )
                generations.append(
                    eventtypes_pb2.EventTypeGenerationDefinition(
                        Generation=descriptor.generation, Schema=schema, PropertyDefaults=defaults
                    )
                )
            registration = eventtypes_pb2.EventTypeRegistration(
                Type=eventtypes_pb2.EventType(Id=latest.id, Generation=latest.generation, Tombstone=latest.tombstone),
                Schema=generations[-1].Schema,
                Generations=generations,
                EventStore=self._event_store,
            )
            _add_migrations(registration, migrations_by_id.get(event_id, ()))
            registrations.append(registration)
            self._by_id[latest.id] = latest_class

        stub = self._connection.stub(eventtypes_pb2_grpc.EventTypesStub)
        result = await stub.RegisterEventTypes(
            eventtypes_pb2.RegisterEventTypesRequest(EventStore=self._event_store, Types=registrations)
        )
        ensure_command_succeeded(result, "register event types")


def _group_migrations(
    instances: Iterable[object], registered: dict[str, list[tuple[EventType, type]]]
) -> dict[str, list[tuple[_Migration, object]]]:
    by_id: dict[str, list[tuple[_Migration, object]]] = {}
    seen: set[tuple[str, int, int]] = set()
    for instance in instances:
        migration = _migration_of(instance)
        previous, current = migration.previous, migration.current
        if current.id not in registered:
            raise InvalidArtifactError(f"Migration for {current.id} has no event class in this registration")
        known = {descriptor.generation for descriptor, _ in registered[current.id]}
        missing = sorted({previous.generation, current.generation} - known)
        if missing:
            raise InvalidArtifactError(
                f"Migration for {current.id} refers to generation(s) {', '.join(map(str, missing))} "
                "that are not registered for that event type"
            )
        key = (current.id, previous.generation, current.generation)
        if key in seen:
            raise InvalidArtifactError(
                f"Multiple migrators for the same event type generations: {previous} to {current}"
            )
        seen.add(key)
        by_id.setdefault(current.id, []).append((migration, instance))
    return by_id


def _add_migrations(
    registration: eventtypes_pb2.EventTypeRegistration, migrations: Iterable[tuple[_Migration, object]]
) -> None:
    for migration, instance in sorted(migrations, key=lambda entry: entry[0].current.generation):
        previous, current = migration.previous.generation, migration.current.generation
        upcast, downcast = _migration_json(instance)
        registration.Migrations.add(
            FromGeneration=previous, ToGeneration=current, UpcastJmesPath=upcast, DowncastJmesPath=downcast
        )
