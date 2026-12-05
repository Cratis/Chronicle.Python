# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
import logging
from collections.abc import AsyncIterator
from importlib.metadata import version
from unittest.mock import AsyncMock, MagicMock, Mock

import grpc
import pytest
from cratis_chronicle_contracts import clients_pb2
from google.protobuf.descriptor_pb2 import FileDescriptorSet

import cratis_chronicle.connection
from cratis_chronicle import ChronicleClient, IncompatibleServerError, __version__

_ENDPOINT = "kernel.example.test:35000"
_CONNECTION = f"chronicle://{_ENDPOINT}/?skipTlsValidation=false"
_CAPABILITY = "multiplexed-observation"


@pytest.fixture
def kernel(monkeypatch: pytest.MonkeyPatch) -> Mock:
    channel = Mock(spec=grpc.aio.Channel, close=AsyncMock())

    async def keep_alives() -> AsyncIterator[clients_pb2.ConnectionKeepAlive]:
        yield clients_pb2.ConnectionKeepAlive()
        await asyncio.Event().wait()

    call = MagicMock()
    call.__aiter__.side_effect = keep_alives
    kernel = Mock(
        CheckCompatibility=AsyncMock(),
        GetDescriptorSet=AsyncMock(),
        Connect=Mock(return_value=call),
        ConnectionKeepAlive=AsyncMock(),
        close_channel=channel.close,
    )
    monkeypatch.setattr(cratis_chronicle.connection.grpc.aio, "secure_channel", Mock(return_value=channel))
    monkeypatch.setattr(cratis_chronicle.connection.clients_pb2_grpc, "ConnectionServiceStub", lambda _: kernel)
    monkeypatch.setattr(cratis_chronicle.connection.OAuthTokenProvider, "get_token", AsyncMock())
    return kernel


def _rpc_error(status: grpc.StatusCode) -> grpc.aio.AioRpcError:
    metadata = grpc.aio.Metadata()
    return grpc.aio.AioRpcError(status, metadata, metadata)


def _legacy_schema(descriptors: FileDescriptorSet, *, missing_connection_method: str | None = None) -> str:
    schema = []
    for file in descriptors.file:
        if not file.service:
            continue
        schema.append(f"package {file.package};")
        for service in file.service:
            schema.append(f"service {service.name} {{")
            for method in service.method:
                if service.name == "ConnectionService" and method.name in (
                    "CheckCompatibility",
                    missing_connection_method,
                ):
                    continue
                request = ("stream " if method.client_streaming else "") + method.input_type
                response = ("stream " if method.server_streaming else "") + method.output_type
                schema.append(f"  rpc {method.name} ({request}) returns ({response});")
            schema.append("}")
    return "\n".join(schema)


@pytest.mark.parametrize("use_legacy_schema", [False, True], ids=["modern", "legacy"])
async def test_connect_accepts_a_compatible_kernel(kernel: Mock, use_legacy_schema: bool) -> None:
    async def accept(request: clients_pb2.CompatibilityRequest) -> clients_pb2.CompatibilityResponse:
        kernel.Connect.assert_not_called()
        assert request.ClientType == "Python"
        assert request.ClientVersion == __version__.partition("+")[0]
        assert request.ProtocolVersion == version("cratis-chronicle-contracts").partition("+")[0]
        descriptors = FileDescriptorSet.FromString(request.DescriptorSet)
        rpcs = {
            (service.name, method.name)
            for file in descriptors.file
            for service in file.service
            for method in service.method
        }
        assert ("ConnectionService", "CheckCompatibility") in rpcs
        assert any(method == "Append" for _, method in rpcs)
        if use_legacy_schema:
            kernel.GetDescriptorSet.return_value = clients_pb2.DescriptorSetResponse(
                SchemaDefinition=_legacy_schema(descriptors)
            )
            raise _rpc_error(grpc.StatusCode.UNIMPLEMENTED)
        return clients_pb2.CompatibilityResponse(IsCompatible=True, Capabilities=[_CAPABILITY])

    kernel.CheckCompatibility.side_effect = accept
    async with ChronicleClient(_CONNECTION, connect_timeout=1):
        kernel.Connect.assert_called_once()
    kernel.CheckCompatibility.assert_awaited_once()


@pytest.mark.parametrize("use_legacy_schema", [False, True], ids=["modern", "legacy"])
async def test_connect_raises_on_incompatible_kernel(kernel: Mock, use_legacy_schema: bool) -> None:
    problems = ["The service expected by this client is missing"]
    if use_legacy_schema:
        kernel.CheckCompatibility.side_effect = _rpc_error(grpc.StatusCode.UNIMPLEMENTED)
        kernel.GetDescriptorSet.return_value = clients_pb2.DescriptorSetResponse(SchemaDefinition='syntax = "proto3";')
    else:
        kernel.CheckCompatibility.return_value = clients_pb2.CompatibilityResponse(
            IsCompatible=False, ServerVersion="20.0.1", ServerProtocolVersion="20.0.0", Incompatibilities=problems
        )

    with pytest.raises(IncompatibleServerError) as result:
        await ChronicleClient(_CONNECTION, connect_timeout=1).connect()

    assert result.value.endpoint == _ENDPOINT
    if use_legacy_schema:
        kernel.GetDescriptorSet.assert_awaited_once()
        assert result.value.incompatibilities
    else:
        assert result.value.incompatibilities == tuple(problems)
    kernel.Connect.assert_not_called()
    kernel.close_channel.assert_awaited_once()


async def test_connect_rejects_legacy_kernel_missing_a_required_rpc(kernel: Mock) -> None:
    async def unimplemented(request: clients_pb2.CompatibilityRequest) -> clients_pb2.CompatibilityResponse:
        descriptors = FileDescriptorSet.FromString(request.DescriptorSet)
        kernel.GetDescriptorSet.return_value = clients_pb2.DescriptorSetResponse(
            SchemaDefinition=_legacy_schema(descriptors, missing_connection_method="ConnectionKeepAlive")
        )
        raise _rpc_error(grpc.StatusCode.UNIMPLEMENTED)

    kernel.CheckCompatibility.side_effect = unimplemented

    with pytest.raises(IncompatibleServerError):
        await ChronicleClient(_CONNECTION, connect_timeout=1).connect()

    kernel.GetDescriptorSet.assert_awaited_once()
    kernel.Connect.assert_not_called()


@pytest.mark.parametrize(
    ("status", "log_level"),
    [
        (grpc.StatusCode.UNIMPLEMENTED, logging.WARNING),
        (grpc.StatusCode.INTERNAL, logging.WARNING),
        (grpc.StatusCode.UNAVAILABLE, logging.DEBUG),
    ],
)
async def test_connect_continues_when_compatibility_cannot_be_checked(
    kernel: Mock, caplog: pytest.LogCaptureFixture, status: grpc.StatusCode, log_level: int
) -> None:
    kernel.CheckCompatibility.side_effect = _rpc_error(status)
    kernel.GetDescriptorSet.side_effect = _rpc_error(grpc.StatusCode.UNIMPLEMENTED)

    with caplog.at_level(logging.DEBUG, logger="cratis_chronicle"):
        async with ChronicleClient(_CONNECTION, connect_timeout=1):
            kernel.Connect.assert_called_once()

    if status == grpc.StatusCode.UNIMPLEMENTED:
        kernel.GetDescriptorSet.assert_awaited_once()
    else:
        kernel.GetDescriptorSet.assert_not_called()
    assert [record.levelno for record in caplog.records if record.name == "cratis_chronicle"] == [log_level]


async def test_connect_can_skip_compatibility_check(kernel: Mock) -> None:
    kernel.CheckCompatibility.return_value = clients_pb2.CompatibilityResponse(IsCompatible=False)

    async with ChronicleClient(_CONNECTION, connect_timeout=1, skip_compatibility_check=True):
        kernel.Connect.assert_called_once()

    kernel.CheckCompatibility.assert_not_called()
    kernel.GetDescriptorSet.assert_not_called()
