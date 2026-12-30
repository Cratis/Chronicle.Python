# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""A capture is declared as text and the kernel holds it; the client gets it there without disturbing a running one."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import captures_pb2 as contracts

from cratis_chronicle import Artifacts, ChronicleCommandError, capture
from cratis_chronicle._wire import from_bcl_guid
from cratis_chronicle.captures import Captures, capture_of

CAPTURE_ID = "3fa85f64-5717-4562-b3fc-2c963f66afa6"
DECLARATION = 'capture ExchangeRates\n    from api "https://example.com/rates"'
AUTHORIZED = {"IsAuthorized": True}


def _details(status: int, declaration: str = DECLARATION) -> contracts.CaptureDetailsResponse:
    return contracts.CaptureDetailsResponse(Id=CAPTURE_ID, Name="ExchangeRates", Declaration=declaration, Status=status)


def _kernel(held: list[contracts.CaptureDetailsResponse] | None = None) -> tuple[Captures, Mock]:
    stub = Mock()
    stub.GetCaptures = AsyncMock(
        return_value=contracts.QueryResult_IEnumerable_CaptureDetailsResponse(**AUTHORIZED, Data=held or [])
    )
    stub.SaveCapture = AsyncMock(
        return_value=contracts.CommandResult_SaveCaptureResponse(
            **AUTHORIZED, Response=contracts.SaveCaptureResponse(Capture=_details(contracts.Stopped))
        )
    )
    stub.StartCapture = AsyncMock(
        return_value=contracts.CommandResult_StartCaptureResponse(
            **AUTHORIZED, Response=contracts.StartCaptureResponse()
        )
    )
    stub.StopCapture = AsyncMock(return_value=contracts.CommandResult(**AUTHORIZED))
    stub.DeleteCapture = AsyncMock(return_value=contracts.CommandResult(**AUTHORIZED))
    stub.ValidateCaptureDeclaration = AsyncMock(
        return_value=contracts.CommandResult_ValidateCaptureDeclarationResponse(
            **AUTHORIZED, Response=contracts.ValidateCaptureDeclarationResponse()
        )
    )
    stub.CapturedEvents = AsyncMock(return_value=contracts.QueryResult_IEnumerable_CapturedEventResponse(**AUTHORIZED))
    connection = Mock()
    connection.stub = Mock(return_value=stub)
    return Captures(connection, "my-store", "Default"), stub


@pytest.mark.asyncio
async def test_every_capture_the_store_holds_comes_back() -> None:
    captures, _ = _kernel([_details(contracts.Started)])

    held = (await captures.get_all())[0]

    assert (held.id, held.name, held.declaration, held.is_started) == (CAPTURE_ID, "ExchangeRates", DECLARATION, True)


@pytest.mark.asyncio
async def test_a_capture_is_addressed_by_the_wire_form_of_its_id() -> None:
    captures, stub = _kernel()

    await captures.stop(CAPTURE_ID)

    request = stub.StopCapture.call_args.args[0]
    assert request.EventStore == "my-store"
    assert from_bcl_guid(request.CaptureId) == uuid.UUID(CAPTURE_ID)


@pytest.mark.asyncio
async def test_an_id_that_is_not_a_guid_is_refused() -> None:
    captures, _ = _kernel()

    with pytest.raises(ValueError):
        await captures.stop("exchange-rates")


@pytest.mark.asyncio
async def test_a_declaration_the_kernel_rejects_comes_back_as_messages_rather_than_raising() -> None:
    captures, stub = _kernel()
    rejection = contracts.SaveCaptureResponse(
        Messages=[contracts.CaptureValidationMessage(Message="unknown source kind 'apo'", Line=2, Column=10)]
    )
    stub.SaveCapture.return_value = contracts.CommandResult_SaveCaptureResponse(**AUTHORIZED, Response=rejection)

    result = await captures.save(CAPTURE_ID, DECLARATION)

    assert not result.is_success
    assert str(result.messages[0]) == "2:10: unknown source kind 'apo'"


@pytest.mark.asyncio
async def test_a_call_the_kernel_refuses_raises() -> None:
    captures, stub = _kernel()
    stub.StopCapture.return_value = contracts.CommandResult(**AUTHORIZED, ExceptionMessages=["no such capture"])

    with pytest.raises(ChronicleCommandError):
        await captures.stop(CAPTURE_ID)


@pytest.mark.asyncio
async def test_captured_events_carry_what_the_capture_appended() -> None:
    captures, stub = _kernel()
    context = contracts.EventContext(
        EventType=contracts.EventType(Id="rate-observed"),
        EventSourceId="usd",
        SequenceNumber=42,
        Occurred=contracts.SerializableDateTimeOffset(Value="2025-01-01T00:00:00+00:00"),
    )
    stub.CapturedEvents.return_value = contracts.QueryResult_IEnumerable_CapturedEventResponse(
        **AUTHORIZED, Data=[contracts.CapturedEventResponse(Id="42", Content='{"rate":1.5}', Context=context)]
    )

    events = await captures.captured_events("ExchangeRates", 10)

    request = stub.CapturedEvents.call_args.args[0]
    assert (request.CaptureName, request.Namespace, request.MaxEvents) == ("ExchangeRates", "Default", 10)
    assert (events[0].event_type_id, events[0].event_source_id, events[0].sequence_number) == (
        "rate-observed",
        "usd",
        42,
    )


@pytest.mark.asyncio
async def test_a_capture_the_kernel_does_not_hold_is_saved_and_started() -> None:
    captures, stub = _kernel()

    result = await captures.register(CAPTURE_ID, DECLARATION)

    assert result.is_success
    stub.SaveCapture.assert_awaited_once()
    stub.StartCapture.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_running_capture_with_the_same_declaration_is_left_alone() -> None:
    captures, stub = _kernel([_details(contracts.Started)])

    result = await captures.register(CAPTURE_ID, DECLARATION)

    assert result.is_success
    stub.SaveCapture.assert_not_awaited()
    stub.StopCapture.assert_not_awaited()
    stub.StartCapture.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_stopped_capture_with_the_same_declaration_is_started_when_it_should_run() -> None:
    captures, stub = _kernel([_details(contracts.Stopped)])

    await captures.register(CAPTURE_ID, DECLARATION)

    stub.SaveCapture.assert_not_awaited()
    stub.StartCapture.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_stopped_capture_stays_stopped_when_it_should_not_run() -> None:
    captures, stub = _kernel([_details(contracts.Stopped)])

    await captures.register(CAPTURE_ID, DECLARATION, start=False)

    stub.StartCapture.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_running_capture_whose_declaration_changed_is_stopped_before_it_is_saved() -> None:
    captures, stub = _kernel(
        [_details(contracts.Started, 'capture ExchangeRates\n    from api "https://old.example.com"')]
    )
    order: list[str] = []
    stub.StopCapture.side_effect = lambda *_: _record(order, "stop", contracts.CommandResult(**AUTHORIZED))
    stub.SaveCapture.side_effect = lambda *_: _record(
        order,
        "save",
        contracts.CommandResult_SaveCaptureResponse(
            **AUTHORIZED, Response=contracts.SaveCaptureResponse(Capture=_details(contracts.Stopped))
        ),
    )
    stub.StartCapture.side_effect = lambda *_: _record(
        order,
        "start",
        contracts.CommandResult_StartCaptureResponse(**AUTHORIZED, Response=contracts.StartCaptureResponse()),
    )

    await captures.register(CAPTURE_ID, DECLARATION)

    assert order == ["stop", "save", "start"]


@pytest.mark.asyncio
async def test_a_declaration_the_kernel_rejects_is_not_started() -> None:
    captures, stub = _kernel()
    rejection = contracts.SaveCaptureResponse(
        Messages=[contracts.CaptureValidationMessage(Message="nope", Line=1, Column=2)]
    )
    stub.SaveCapture.return_value = contracts.CommandResult_SaveCaptureResponse(**AUTHORIZED, Response=rejection)

    result = await captures.register(CAPTURE_ID, DECLARATION)

    assert not result.is_success
    stub.StartCapture.assert_not_awaited()


def _record(order: list[str], step: str, result: object) -> object:
    order.append(step)
    return result


@pytest.mark.asyncio
async def test_a_decorated_class_is_registered_on_discovery() -> None:
    @capture(CAPTURE_ID, DECLARATION)
    class ExchangeRates: ...

    captures, stub = _kernel()

    await captures.register_discovered(Artifacts.of([ExchangeRates]).captures)

    assert capture_of(ExchangeRates) is not None
    stub.SaveCapture.assert_awaited_once()
    stub.StartCapture.assert_awaited_once()


def test_a_capture_with_an_empty_declaration_is_refused_when_it_is_declared() -> None:
    with pytest.raises(ValueError):
        capture(CAPTURE_ID, "   ")


def test_a_capture_with_an_id_that_is_not_a_guid_is_refused_when_it_is_declared() -> None:
    with pytest.raises(ValueError):
        capture("exchange-rates", DECLARATION)


def test_artifacts_without_captures_default_to_none() -> None:
    assert Artifacts().captures == ()


PAGED = """capture Customers
  source api
    api CustomersApi
    route /customers
    poll 5m
    response data.items
    paging token meta.cursor as after
    pages 20
  key id
  append CustomerChanged
    when status
    status = $.status
"""


async def test_the_response_and_paging_settings_travel_in_the_declaration_text() -> None:
    captures, stub = _kernel()

    await captures.register(CAPTURE_ID, PAGED)

    assert stub.SaveCapture.await_args.args[0].Declaration == PAGED
