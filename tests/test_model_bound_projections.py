# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any

import pytest
from cratis_chronicle_contracts import projections_pb2

from cratis_chronicle import (
    Artifacts,
    InvalidArtifactError,
    ProjectionBuilder,
    add_from,
    children_from,
    count,
    decrement,
    event_type,
    from_event,
    increment,
    join,
    model_bound,
    no_auto_map,
    not_projected,
    not_rewindable,
    projection,
    read_model,
    removed_with,
    set_from,
    set_from_context,
    set_from_event_source_id,
    set_value,
    subtract_from,
)
from cratis_chronicle.event_store import _projection_artifact
from cratis_chronicle.projections import build_definition, projection_descriptor_of


@event_type
@dataclass
class BookAdded:
    title: str = ""
    author_id: str = ""
    price: int = 0


@event_type
@dataclass
class BookBorrowed:
    amount: int = 0


@event_type
@dataclass
class BookReturned:
    amount: int = 0


@event_type
@dataclass
class BookRemoved:
    reason: str = ""


@event_type
@dataclass
class AuthorRenamed:
    name: str = ""


@event_type
@dataclass
class ReviewWritten:
    review_id: str = ""
    text: str = ""


@event_type
@dataclass
class ReviewDeleted:
    review_id: str = ""


@dataclass
class Review:
    review_id: str = ""
    text: str = ""
    written: Annotated[datetime | None, set_from_context(ReviewWritten, "occurred")] = None


@from_event(BookAdded)
@removed_with(BookRemoved)
@dataclass
class Book:
    title: str = ""
    added: Annotated[datetime | None, set_from_context(BookAdded, "occurred")] = None
    shelf: Annotated[str, set_from_event_source_id(BookAdded)] = ""
    name: Annotated[str, set_from(BookAdded, "title")] = ""
    times_borrowed: Annotated[int, increment(BookBorrowed), decrement(BookReturned)] = 0
    borrowings: Annotated[int, count(BookBorrowed)] = 0
    on_loan: Annotated[int, add_from(BookBorrowed, "amount"), subtract_from(BookReturned, "amount")] = 0
    available: Annotated[bool, set_value(BookBorrowed, False), set_value(BookReturned, True)] = True
    author_id: str = ""
    author_name: Annotated[str, join(AuthorRenamed, on="author_id", property="name")] = ""
    cover: Annotated[str, not_projected] = ""
    reviews: Annotated[
        list[Review],
        children_from(ReviewWritten, key="review_id"),
        removed_with(ReviewDeleted, key="review_id"),
    ] = field(default_factory=list)


@projection(Book, id="Book")
class DeclarativeBook:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(BookAdded).set("added", from_context="occurred").set_from_event_source_id("shelf").set(
            "name", from_="title"
        )
        builder.removed_with(BookRemoved)
        builder.from_(BookBorrowed).increment("times_borrowed").count("borrowings").add("on_loan", "amount").set_value(
            "available", False
        )
        builder.from_(BookReturned).decrement("times_borrowed").subtract("on_loan", "amount").set_value(
            "available", True
        )
        builder.join(AuthorRenamed, on="author_id").set("author_name", from_="name")
        reviews = builder.children("reviews", identified_by="review_id")
        reviews.from_(ReviewWritten, key="review_id").set("written", from_context="occurred")
        reviews.removed_with(ReviewDeleted, key="review_id", parent_key="$eventSourceId")
        builder._not_auto_mapped.append("cover")


@not_rewindable
@no_auto_map
@from_event(BookAdded, key="author_id")
@dataclass
class AuthorShelf:
    title: str = ""


@model_bound(id="prices", event_sequence="inbox")
@dataclass
class Prices:
    total: Annotated[int, add_from(BookAdded, "price")] = 0


def test_a_model_bound_read_model_sends_what_the_equivalent_declarative_projection_sends() -> None:
    assert build_definition(Book) == build_definition(DeclarativeBook())


def test_class_options_reach_the_definition() -> None:
    definition = build_definition(AuthorShelf)

    assert definition.Identifier == "AuthorShelf"
    assert definition.IsRewindable is False
    assert definition.AutoMap == projections_pb2.Disabled
    assert [(entry.Key.Id, entry.Value.Key) for entry in definition.From] == [("BookAdded", "authorId")]


def test_model_bound_names_the_projection_and_its_event_sequence() -> None:
    definition = build_definition(Prices)

    assert (definition.Identifier, definition.EventSequenceId) == ("prices", "inbox")
    assert dict(definition.From[0].Value.Properties) == {"total": "$add(price)"}


def test_model_bound_read_models_are_registered_as_projections_without_an_instance() -> None:
    artifacts = Artifacts.of([Book, Prices])

    assert artifacts.projections == (Book, Prices)
    assert _projection_artifact(Book, lambda cls: pytest.fail("must not instantiate")) is Book


def test_the_projection_id_follows_a_read_model_id_set_after_the_model_bound_decorators() -> None:
    @read_model(id="renamed")
    @from_event(BookAdded)
    @dataclass
    class Renamed:
        title: str = ""

    assert build_definition(Renamed).Identifier == "renamed"
    descriptor = projection_descriptor_of(Renamed)
    assert descriptor is not None and descriptor.identifier == "renamed"


@dataclass
class Unknown:
    title: Annotated[str, set_from(BookAdded, "missing")] = ""


@dataclass
class Twice:
    title: Annotated[str, set_from(BookAdded), set_from(BookAdded, "title")] = ""


@dataclass
class Joined:
    a_id: str = ""
    b_id: str = ""
    a: Annotated[str, join(AuthorRenamed, on="a_id", property="name")] = ""
    b: Annotated[str, join(AuthorRenamed, on="b_id", property="name")] = ""


@dataclass
class NoIdentity:
    reviews: Annotated[list[Review], children_from(ReviewWritten)] = field(default_factory=list)


@dataclass
class NotAList:
    review: Annotated[Review, children_from(ReviewWritten, key="review_id")] = field(default_factory=Review)


@dataclass
class StrayRemoval:
    title: Annotated[str, removed_with(BookRemoved)] = ""


@dataclass
class UndeclaredChildEvent:
    reviews: Annotated[list[Book], children_from(ReviewWritten, key="review_id")] = field(default_factory=list)


@pytest.mark.parametrize(
    ("read_model_class", "message"),
    [
        (Unknown, "no property 'missing'"),
        (Twice, "more than once"),
        (Joined, "on both"),
        (NoIdentity, "identified_by"),
        (NotAList, r"typed list\[Child\]"),
        (StrayRemoval, "needs children_from"),
        (UndeclaredChildEvent, "which no children_from declares"),
    ],
)
def test_invalid_annotations_are_refused(read_model_class: type, message: str) -> None:
    decorated: Any = model_bound(read_model_class)

    with pytest.raises(InvalidArtifactError, match=message):
        build_definition(decorated)


def test_a_model_bound_class_without_events_is_refused() -> None:
    @model_bound
    @dataclass
    class Empty:
        title: str = ""

    with pytest.raises(InvalidArtifactError, match="maps no events"):
        build_definition(Empty)


def test_a_plain_class_is_not_a_projection() -> None:
    with pytest.raises(InvalidArtifactError, match="is not a projection"):
        build_definition(Review)


@event_type
@dataclass
class ProductRenamed:
    name: str = ""


@dataclass
class OrderLine:
    product_id: str = ""
    product_name: Annotated[str, join(ProductRenamed, property="name")] = ""


@dataclass
class OrderLineJoiningExplicitly:
    product_id: str = ""
    catalog_id: str = ""
    product_name: Annotated[str, join(ProductRenamed, on="catalog_id", property="name")] = ""


@dataclass
class OrderLineIdentifiedByEventSource:
    product_name: Annotated[str, join(ProductRenamed, property="name")] = ""


@dataclass
class OrderWithLines:
    lines: Annotated[list[OrderLine], children_from(ReviewWritten, identified_by="product_id")] = field(
        default_factory=list
    )


@dataclass
class OrderWithExplicitJoinLines:
    lines: Annotated[list[OrderLineJoiningExplicitly], children_from(ReviewWritten, identified_by="product_id")] = (
        field(default_factory=list)
    )


@dataclass
class OrderWithEventSourceIdentifiedLines:
    lines: Annotated[
        list[OrderLineIdentifiedByEventSource], children_from(ReviewWritten, identified_by="$eventSourceId")
    ] = field(default_factory=list)


@dataclass
class OrderWithProductName:
    product_name: Annotated[str, join(ProductRenamed, property="name")] = ""


def _joins_of(read_model_class: type, *path: str) -> list[tuple[str, str]]:
    decorated: Any = model_bound(read_model_class)
    scope = build_definition(decorated)
    for name in path:
        scope = scope.Children[name]
    return [(entry.Value.On, entry.Value.Key) for entry in scope.Join]


@pytest.mark.parametrize(
    ("read_model_class", "path", "expected_on"),
    [
        (OrderWithLines, ("lines",), "productId"),
        (OrderWithExplicitJoinLines, ("lines",), "catalogId"),
        (OrderWithProductName, (), "productName"),
    ],
)
def test_a_join_goes_through_the_event_source_id_and_defaults_to_the_child_identity_inside_children(
    read_model_class: type, path: tuple[str, ...], expected_on: str
) -> None:
    assert _joins_of(read_model_class, *path) == [(expected_on, "$eventSourceId")]


def test_a_child_join_without_on_is_refused_when_the_child_is_identified_by_the_event_source_id() -> None:
    decorated: Any = model_bound(OrderWithEventSourceIdentifiedLines)

    with pytest.raises(InvalidArtifactError, match="identified by the event source id"):
        build_definition(decorated)
