# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""The client artifacts of an application: event types, migrations, reactors, reducers, projections and constraints.

Every decorator records the class it decorates, so :meth:`Artifacts.discover` finds what is imported, and can import
whole packages first. Pass an explicit :class:`Artifacts` to the client to register exactly what you list instead.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .captures import registered_captures
from .constraints import registered_constraints
from .event_sources import EventSourceDefinition, registered_event_sources
from .events import registered_event_types
from .migrations import registered_migrations
from .projections import registered_projections
from .reactors import registered_reactors
from .reducers import registered_reducers

__all__ = ["Artifacts", "InstanceFactory"]

InstanceFactory = Callable[[type], object]
"""Creates the instance of a migration, reactor, reducer, projection or constraint class; plugs in a container."""


@dataclass(frozen=True)
class Artifacts:
    """The artifacts an event store registers with the kernel when it is first used."""

    event_types: tuple[type, ...] = ()
    reactors: tuple[type, ...] = ()
    reducers: tuple[type, ...] = ()
    projections: tuple[type, ...] = ()
    constraints: tuple[type, ...] = ()
    instance_factory: InstanceFactory = field(default=lambda cls: cls())
    event_sources: tuple[type | EventSourceDefinition, ...] = ()
    migrations: tuple[type, ...] = ()
    captures: tuple[type, ...] = ()

    @classmethod
    def discover(cls, *packages: str, instance_factory: InstanceFactory | None = None) -> Artifacts:
        """Import every module of ``packages``, then collect every decorated class imported so far."""
        for package in packages:
            _import_package(package)
        return cls(
            event_types=tuple(registered_event_types()),
            reactors=tuple(registered_reactors()),
            reducers=tuple(registered_reducers()),
            projections=tuple(registered_projections()),
            constraints=tuple(registered_constraints()),
            event_sources=tuple(registered_event_sources()),
            migrations=tuple(registered_migrations()),
            captures=registered_captures(),
            **({"instance_factory": instance_factory} if instance_factory else {}),
        )

    @classmethod
    def of(
        cls, artifacts: Iterable[type | EventSourceDefinition], *, instance_factory: InstanceFactory | None = None
    ) -> Artifacts:
        """Sort decorated classes and event source definitions into their kinds."""
        items = list(artifacts)
        classes = [item for item in items if isinstance(item, type)]
        events, reactors, reducers = registered_event_types(), registered_reactors(), registered_reducers()
        projections, constraints = registered_projections(), set(registered_constraints())
        sources = registered_event_sources()
        migrations = set(registered_migrations())
        captures = set(registered_captures())
        return cls(
            event_types=tuple(item for item in classes if item in events),
            reactors=tuple(item for item in classes if item in reactors),
            reducers=tuple(item for item in classes if item in reducers),
            projections=tuple(item for item in classes if item in projections),
            constraints=tuple(item for item in classes if item in constraints),
            event_sources=tuple(item for item in items if isinstance(item, EventSourceDefinition) or item in sources),
            migrations=tuple(filter(migrations.__contains__, classes)),
            captures=tuple(item for item in classes if item in captures),
            **({"instance_factory": instance_factory} if instance_factory else {}),
        )


def _import_package(name: str) -> None:
    package = importlib.import_module(name)
    for module in pkgutil.walk_packages(getattr(package, "__path__", []), prefix=f"{name}."):
        importlib.import_module(module.name)
