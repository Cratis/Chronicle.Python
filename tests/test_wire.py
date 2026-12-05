# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import ChronicleCommandError
from cratis_chronicle._wire import ensure_command_succeeded, from_bcl_guid, parse_datetime, to_bcl_guid


def test_a_uuid_travels_in_the_mixed_endian_layout_of_a_dotnet_guid() -> None:
    value = uuid.UUID("01020304-0506-0708-090a-0b0c0d0e0f10")

    guid = to_bcl_guid(value)

    # Data1, Data2 and Data3 are little-endian in a .NET Guid; Data4 is kept as is.
    assert guid.lo.to_bytes(8, "little") == bytes([4, 3, 2, 1, 6, 5, 8, 7])
    assert guid.hi.to_bytes(8, "little") == bytes(range(9, 17))
    assert from_bcl_guid(guid) == value


def test_a_dotnet_timestamp_with_seven_fractional_digits_parses() -> None:
    parsed = parse_datetime("2024-01-15T12:30:00.1234567+02:00")

    assert parsed == datetime(2024, 1, 15, 10, 30, 0, 123456, tzinfo=timezone.utc)
    assert parsed is not None and parsed.utcoffset() == timedelta(hours=2)


def test_a_utc_timestamp_marked_z_parses() -> None:
    assert parse_datetime("2024-01-15T12:30:00Z") == datetime(2024, 1, 15, 12, 30, tzinfo=timezone.utc)


def test_a_refused_command_raises_with_its_messages() -> None:
    result = sequences_pb2.CommandResult(
        IsAuthorized=True,
        ExceptionMessages=["boom"],
        ValidationResults=[
            sequences_pb2.ValidationResult(Severity=sequences_pb2.Error, Message="invalid"),
            sequences_pb2.ValidationResult(Severity=sequences_pb2.Warning, Message="only a warning"),
        ],
    )

    with pytest.raises(ChronicleCommandError) as raised:
        ensure_command_succeeded(result, "do it")

    assert raised.value.messages == ("boom", "invalid")
