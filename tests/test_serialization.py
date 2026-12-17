# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import enum
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest

from cratis_chronicle import concept
from cratis_chronicle.schemas import json_schema
from cratis_chronicle.serialization import deserialize, format_timedelta, from_json, parse_timedelta, to_json


@concept
@dataclass(frozen=True)
class AuthorId:
    value: uuid.UUID


class Genre(enum.Enum):
    FICTION = "fiction"
    POETRY = "poetry"


@dataclass
class Address:
    street_name: str


@dataclass
class Author:
    author_id: AuthorId
    full_name: str
    genre: Genre
    born: datetime
    royalties: Decimal
    reading_time: timedelta
    address: Address
    nick_names: list[str] = field(default_factory=list)
    agent: str | None = None


def _author() -> Author:
    return Author(
        author_id=AuthorId(uuid.UUID("8f4c1f4e-1c1a-4a59-9b1b-61c0f5a4d1aa")),
        full_name="Ursula K. Le Guin",
        genre=Genre.FICTION,
        born=datetime(1929, 10, 21, tzinfo=timezone.utc),
        royalties=Decimal("12.5"),
        reading_time=timedelta(days=1, hours=2, minutes=3, seconds=4, microseconds=500000),
        address=Address(street_name="Main"),
        nick_names=["Ursula"],
    )


def test_properties_travel_camel_cased_and_values_in_their_wire_forms() -> None:
    data = json.loads(to_json(_author()))

    assert data == {
        "authorId": "8f4c1f4e-1c1a-4a59-9b1b-61c0f5a4d1aa",
        "fullName": "Ursula K. Le Guin",
        "genre": "fiction",
        "born": "1929-10-21T00:00:00+00:00",
        "royalties": 12.5,
        "readingTime": "1.02:03:04.5000000",
        "address": {"streetName": "Main"},
        "nickNames": ["Ursula"],
        "agent": None,
    }


def test_a_serialized_value_deserializes_to_an_equal_value() -> None:
    author = _author()

    assert from_json(Author, to_json(author)) == author


def test_a_negative_duration_round_trips() -> None:
    assert parse_timedelta(format_timedelta(timedelta(minutes=-90))) == timedelta(minutes=-90)


def test_the_schema_names_properties_like_the_wire_and_describes_concepts_as_their_value() -> None:
    schema = json_schema(Author)

    assert schema["properties"]["authorId"] == {"type": "string", "format": "guid"}
    assert schema["properties"]["born"] == {"type": "string", "format": "date-time-offset"}
    assert schema["properties"]["address"]["properties"] == {"streetName": {"type": "string"}}
    assert schema["properties"]["agent"] == {"type": ["string", "null"]}
    assert "agent" not in schema["required"] and "fullName" in schema["required"]


@dataclass
class Payment:
    amount: Decimal
    rate: float


def test_a_high_precision_decimal_travels_as_a_number_with_its_exact_digits() -> None:
    text = to_json(Payment(amount=Decimal("1234567890.123456789"), rate=0.1))

    assert text == '{"amount":1234567890.123456789,"rate":0.1}'


def test_a_high_precision_decimal_reads_back_unchanged_and_a_float_stays_a_float() -> None:
    payment = from_json(Payment, '{"amount":1234567890.123456789,"rate":0.1}')

    assert payment == Payment(amount=Decimal("1234567890.123456789"), rate=0.1)
    assert type(payment.rate) is float


def test_untyped_fractional_numbers_read_as_floats() -> None:
    data = from_json(dict, '{"rate":0.1,"items":[2.5]}')

    assert data == {"rate": 0.1, "items": [2.5]}
    assert type(data["items"][0]) is float


@pytest.mark.parametrize("value", ["Infinity", "-Infinity", "NaN"])
def test_a_decimal_without_a_json_number_form_is_refused(value: str) -> None:
    with pytest.raises(ValueError):
        to_json(Payment(amount=Decimal(value), rate=0.1))


@pytest.mark.parametrize("value", ["1E-100000", "1.5E+100000"])
def test_a_decimal_with_an_extreme_exponent_stays_as_short_as_its_digits(value: str) -> None:
    text = to_json(Payment(amount=Decimal(value), rate=0.1))

    assert len(text) < 64
    assert from_json(Payment, text).amount == Decimal(value)


def test_a_large_whole_decimal_travels_as_an_exact_integer() -> None:
    assert from_json(dict, to_json({"n": Decimal("1E31")})) == {"n": 10**31}


@dataclass
class Count:
    value: int


def test_a_fractional_number_read_into_an_int_converts_as_a_float_does() -> None:
    assert from_json(Count, '{"value":0.99999999999999999}').value == 1


def test_deserialize_keeps_a_decimal_handed_to_it_by_a_direct_caller() -> None:
    exact = Decimal("0.99999999999999999")

    assert deserialize(int, exact) == 0
    assert deserialize(Any, exact) is exact
    assert deserialize(dict, {"rate": exact}) == {"rate": exact}
