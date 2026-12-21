# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Model-bound projections: the read model class says how events map onto it, without a separate projection class.

Class decorators declare the events a read model is built from or removed with; markers in ``typing.Annotated``
say how a field gets its value::

    @from_event(BookAdded)
    @removed_with(BookRemoved)
    @dataclass
    class Book:
        title: str = ""
        added: Annotated[datetime | None, set_from_context(BookAdded, "occurred")] = None
        times_borrowed: Annotated[int, increment(BookBorrowed)] = 0
        available: Annotated[bool, set_value(BookBorrowed, False)] = True
        author_name: Annotated[str, join(AuthorRenamed, on="author_id", property="name")] = ""
        reviews: Annotated[
            list[Review],
            children_from(ReviewWritten, key="review_id"),
            removed_with(ReviewDeleted, key="review_id"),
        ] = field(default_factory=list)

The kernel receives the same definition as from the equivalent :func:`~cratis_chronicle.projection` with a
``define`` method, and properties with the same name on the event and the read model are mapped automatically.
Every class decorator here registers the read model as a projection; a read model whose annotations are all on its
fields needs :func:`model_bound`. The fields of a child class (the element type of a :func:`children_from` field)
take the same markers, for the events the parent declares with :func:`children_from`.
"""

from __future__ import annotations

import dataclasses
import typing
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar, get_args, get_origin, get_type_hints, overload

from .errors import InvalidArtifactError
from .event_sequences import EVENT_LOG
from .projections import (
    _ATTRIBUTE,
    _REGISTERED,
    EVENT_SOURCE_ID,
    FromBuilder,
    JoinBuilder,
    ProjectionBuilder,
    ProjectionDescriptor,
    _Definition,
    _path,
)
from .serialization import camel_case

__all__ = [
    "add_from",
    "children_from",
    "count",
    "decrement",
    "from_event",
    "increment",
    "join",
    "model_bound",
    "no_auto_map",
    "not_projected",
    "not_rewindable",
    "removed_with",
    "set_from",
    "set_from_context",
    "set_from_event_source_id",
    "set_value",
    "subtract_from",
]

C = TypeVar("C", bound=type)
_MODEL = "__chronicle_model_bound__"


@dataclass(frozen=True)
class _Marker:
    """One annotation on a read model field: how the event ``event`` changes it."""

    kind: str
    event: type | None = None
    property: str | None = None
    value: Any = None
    on: str | None = None
    key: str | None = None
    parent_key: str | None = None
    identified_by: str | None = None


@dataclass(frozen=True)
class _RemovedWith(_Marker):
    """:func:`removed_with`: a class decorator on a read model, or a field marker on a children field."""

    def __call__(self, target: C) -> C:
        _model_of(target).removed_with.insert(0, self)
        return target


@dataclass
class _Model:
    """What the class decorators of one model-bound read model declare."""

    from_events: list[_Marker] = dataclasses.field(default_factory=list)
    removed_with: list[_Marker] = dataclasses.field(default_factory=list)
    rewindable: bool = True
    auto_map: bool = True


def _model_of(target: type) -> _Model:
    """The declarations of ``target``, registering it as a model-bound projection the first time."""
    if not isinstance(target, type):
        raise InvalidArtifactError("Model-bound projection decorators go on a read model class")
    model = target.__dict__.get(_MODEL)
    if model is None:
        model = _Model()
        setattr(target, _MODEL, model)
        _register(target, ProjectionDescriptor("", target, define=_definer(target)))
    return model


def _register(target: type, descriptor: ProjectionDescriptor) -> None:
    setattr(target, _ATTRIBUTE, descriptor)
    _REGISTERED[target] = descriptor


@overload
def model_bound(target: C, /) -> C: ...


@overload
def model_bound(*, id: str | None = None, event_sequence: str = EVENT_LOG, active: bool = True) -> Callable[[C], C]: ...


def model_bound(
    target: C | None = None, /, *, id: str | None = None, event_sequence: str = EVENT_LOG, active: bool = True
) -> C | Callable[[C], C]:
    """Register a read model as a model-bound projection, optionally naming it or reading another event sequence.

    The other class decorators register the read model too; this one is needed only when every annotation is on a
    field, or to set the projection id (default: the read model id) or the event sequence.
    """

    def decorate(cls: C) -> C:
        _model_of(cls)
        _register(cls, ProjectionDescriptor(id or "", cls, event_sequence, active, define=_definer(cls)))
        return cls

    return decorate(target) if target is not None else decorate


def from_event(event: type, *, key: str | None = None, parent_key: str | None = None) -> Callable[[C], C]:
    """Build the read model from ``event``, mapping same-named properties; repeat it for each event.

    ``key`` is the event property identifying the read model instance (default: the event source id).
    """

    def decorate(cls: C) -> C:
        _model_of(cls).from_events.insert(0, _Marker("from", event, key=key, parent_key=parent_key))
        return cls

    return decorate


def removed_with(event: type, *, key: str | None = None, parent_key: str | None = None) -> _RemovedWith:
    """Remove the read model instance when ``event`` is appended; on a children field, remove the child instead."""
    return _RemovedWith("removed_with", event, key=key, parent_key=parent_key)


def not_rewindable(cls: C) -> C:
    """The projection only moves forward; it is never replayed from the start of the event sequence."""
    _model_of(cls).rewindable = False
    return cls


def no_auto_map(cls: C) -> C:
    """Map only the properties annotated explicitly."""
    _model_of(cls).auto_map = False
    return cls


def set_from(event: type, property: str | None = None) -> _Marker:
    """Set the field from the ``property`` of ``event`` (default: the property with the field's name)."""
    return _Marker("set", event, property)


def set_from_context(event: type, property: str | None = None) -> _Marker:
    """Set the field from a property of the event context, such as ``occurred`` (default: the field's name)."""
    return _Marker("context", event, property)


def set_from_event_source_id(event: type) -> _Marker:
    """Set the field to the id of the event source ``event`` was appended for."""
    return _Marker("event_source_id", event)


def set_value(event: type, value: Any) -> _Marker:
    """Set the field to the constant ``value`` when ``event`` is appended."""
    return _Marker("value", event, value=value)


def add_from(event: type, property: str | None = None) -> _Marker:
    """Add the ``property`` of ``event`` (default: the field's name) to the field."""
    return _Marker("add", event, property)


def subtract_from(event: type, property: str | None = None) -> _Marker:
    """Subtract the ``property`` of ``event`` (default: the field's name) from the field."""
    return _Marker("subtract", event, property)


def increment(event: type) -> _Marker:
    """Add one to the field for each ``event``."""
    return _Marker("increment", event)


def decrement(event: type) -> _Marker:
    """Subtract one from the field for each ``event``."""
    return _Marker("decrement", event)


def count(event: type) -> _Marker:
    """Count the ``event`` occurrences into the field."""
    return _Marker("count", event)


def join(event: type, *, on: str | None = None, property: str | None = None) -> _Marker:
    """Set the field from ``event`` of another event source, whose id the read model holds in ``on``.

    ``on`` defaults to the field's name, ``property`` (the event property) to the field's name.
    """
    return _Marker("join", event, property, on=on)


def children_from(
    event: type, *, key: str | None = None, identified_by: str | None = None, parent_key: str | None = None
) -> _Marker:
    """Add or update a child in the ``list[Child]`` field for each ``event``; repeat it for each event.

    ``key`` is the event property identifying the child (default: the event source id), ``identified_by`` the child
    property holding that identity (default: ``key``), ``parent_key`` the event property identifying the parent
    (default: the event source id).
    """
    return _Marker("children", event, key=key, identified_by=identified_by, parent_key=parent_key)


not_projected = _Marker("not_projected")
"""The field is not written by the projection, and same-named event properties are not mapped onto it."""


def _definer(cls: type) -> Callable[[ProjectionBuilder], None]:
    def define(builder: ProjectionBuilder) -> None:
        model = cls.__dict__[_MODEL]
        builder._rewindable = model.rewindable
        builder._auto_map = model.auto_map
        froms: dict[Any, FromBuilder] = {_event(marker): _from(builder, marker) for marker in model.from_events}
        for marker in model.removed_with:
            _check(marker.event, marker.key, "key")
            builder.removed_with(_event(marker), key=marker.key, parent_key=marker.parent_key)
        _fields_into(builder, cls, froms, children_events=None)

    return define


def _from(definition: _Definition, marker: _Marker) -> FromBuilder:
    _check(marker.event, marker.key, "key")
    _check(marker.event, marker.parent_key, "parent_key")
    return definition.from_(_event(marker), key=marker.key, parent_key=marker.parent_key)


def _fields_into(
    definition: _Definition,
    cls: type,
    froms: dict[Any, FromBuilder],
    children_events: set[type] | None,
    child_identity: str | None = None,
) -> None:
    """Translate the field markers of ``cls`` into ``definition``.

    ``children_events`` holds the events a parent declared for a child class; a child field marker for another event
    has no key to find the child by, so it is refused.
    ``child_identity`` is the identity of the children definition being filled; a join without ``on`` uses it.
    """
    joins: dict[type, JoinBuilder] = {}
    mapped: set[tuple[str, type]] = set()
    for name, markers in _annotated_fields(cls).items():
        has_children = any(marker.kind == "children" for marker in markers)
        for marker in markers:
            if marker.kind == "not_projected":
                definition._not_auto_mapped.append(_path(name))
            elif marker.kind == "children" or (marker.kind == "removed_with" and has_children):
                continue
            elif marker.kind == "removed_with":
                raise InvalidArtifactError(
                    f"'{cls.__qualname__}.{name}': @removed_with on a field needs children_from on the same field"
                )
            elif marker.kind == "join":
                _join(joins, definition, cls, name, marker, child_identity)
            else:
                event = _event(marker)
                if (name, event) in mapped:
                    raise InvalidArtifactError(
                        f"'{cls.__qualname__}.{name}' is mapped from '{event.__qualname__}' more than once"
                    )
                mapped.add((name, event))
                if children_events is not None and event not in children_events:
                    raise InvalidArtifactError(
                        f"'{cls.__qualname__}.{name}' maps '{event.__qualname__}', which no children_from declares "
                        f"for '{cls.__qualname__}'"
                    )
                builder = froms.get(event)
                if builder is None:
                    builder = froms[event] = definition.from_(event)
                _map(builder, name, marker)
        _children_into(definition, cls, name, markers)


def _annotated_fields(cls: type) -> dict[str, list[_Marker]]:
    hints = get_type_hints(cls, include_extras=True)
    fields = (
        [field.name for field in dataclasses.fields(cls)]
        if dataclasses.is_dataclass(cls)
        else [name for name in hints if not name.startswith("_")]
    )
    result: dict[str, list[_Marker]] = {}
    for name in fields:
        hint = hints.get(name)
        if get_origin(hint) is typing.Annotated:
            markers = [item for item in get_args(hint)[1:] if isinstance(item, _Marker)]
            if markers:
                result[name] = markers
    return result


def _map(builder: FromBuilder, name: str, marker: _Marker) -> None:
    kind = marker.kind
    if kind in ("set", "add", "subtract"):
        _check(marker.event, marker.property, "property")
    if kind == "set":
        builder.set(name, from_=marker.property)
    elif kind == "context":
        builder.set(name, from_context=marker.property or name)
    elif kind == "event_source_id":
        builder.set_from_event_source_id(name)
    elif kind == "value":
        builder.set_value(name, marker.value)
    elif kind == "add":
        builder.add(name, marker.property or name)
    elif kind == "subtract":
        builder.subtract(name, marker.property or name)
    elif kind == "increment":
        builder.increment(name)
    elif kind == "decrement":
        builder.decrement(name)
    elif kind == "count":
        builder.count(name)
    else:  # pragma: no cover - every marker function produces a known kind
        raise InvalidArtifactError(f"Unknown model-bound marker '{kind}'")


def _join(
    joins: dict[type, JoinBuilder],
    definition: _Definition,
    cls: type,
    name: str,
    marker: _Marker,
    child_identity: str | None,
) -> None:
    event = _event(marker)
    _check(event, marker.property, "property")
    on = marker.on
    if not on:
        if child_identity == EVENT_SOURCE_ID:
            raise InvalidArtifactError(
                f"'{cls.__qualname__}.{name}' joins '{event.__qualname__}' without on=, but the child is identified "
                "by the event source id; pass an explicit on= naming the child property to join on"
            )
        on = child_identity or name
    builder = joins.get(event)
    if builder is None:
        builder = joins[event] = definition.join(event, on=on)
    elif builder.on != _path(on):
        raise InvalidArtifactError(
            f"'{cls.__qualname__}' joins '{event.__qualname__}' on both '{builder.on}' and '{_path(on)}'"
        )
    builder.set(name, from_=marker.property)


def _children_into(definition: _Definition, cls: type, name: str, markers: list[_Marker]) -> None:
    children = [marker for marker in markers if marker.kind == "children"]
    removals = [marker for marker in markers if marker.kind == "removed_with"]
    if not children:
        return
    child_class = _child_class(cls, name)
    identities = {marker.identified_by or marker.key for marker in children}
    if None in identities or len(identities) != 1:
        raise InvalidArtifactError(
            f"'{cls.__qualname__}.{name}': every children_from needs the same identified_by (or key) "
            "naming the child property that identifies a child"
        )
    builder = definition.children(name, identified_by=str(identities.pop()))
    builder._auto_map = definition._auto_map
    froms = {_event(marker): _from(builder, marker) for marker in children}
    for marker in removals:
        _check(marker.event, marker.key, "key")
        builder.removed_with(_event(marker), key=marker.key, parent_key=marker.parent_key or EVENT_SOURCE_ID)
    _fields_into(builder, child_class, froms, children_events=set(froms), child_identity=builder.identified_by)


def _child_class(cls: type, name: str) -> type:
    hint = get_type_hints(cls)[name]
    args = get_args(hint)
    if get_origin(hint) in (list, tuple) and args and isinstance(args[0], type):
        return args[0]
    raise InvalidArtifactError(f"'{cls.__qualname__}.{name}' holds children, so it must be typed list[Child]")


def _event(marker: _Marker) -> type:
    assert marker.event is not None
    return marker.event


def _check(event: type | None, path: str | None, what: str) -> None:
    """Refuse an event property ``path`` the event class does not have (when it declares its fields)."""
    if event is None or path is None:
        return
    try:
        hints = get_type_hints(event)
    except Exception:  # noqa: BLE001 - an event whose hints cannot be resolved is not checked
        return
    if hints and path.split(".")[0] not in hints:
        raise InvalidArtifactError(
            f"'{event.__qualname__}' has no property '{path}' ({what}); "
            f"it has {', '.join(sorted(hints))} (sent as {', '.join(sorted(camel_case(h) for h in hints))})"
        )
