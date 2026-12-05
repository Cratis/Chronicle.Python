# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""The wire contract pre-flight, including the service signature check used by older kernels."""

from __future__ import annotations

import logging
import re
from functools import cache
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
from pkgutil import walk_packages

import cratis_chronicle_contracts
import grpc
from cratis_chronicle_contracts import clients_pb2, clients_pb2_grpc
from google.protobuf.descriptor import FileDescriptor  # type: ignore[import-untyped]
from google.protobuf.descriptor_pb2 import FileDescriptorSet  # type: ignore[import-untyped]
from google.protobuf.empty_pb2 import Empty  # type: ignore[import-untyped]

from .errors import IncompatibleServerError

_LOGGER = logging.getLogger("cratis_chronicle")
_MethodSignature = tuple[str, str, bool, bool]
_SCHEMA_ENTRY = re.compile(
    r"^\s*(?:package\s+(?P<package>[\w.]+)\s*;|service\s+(?P<service>\w+)\s*\{|"
    r"rpc\s+(?P<method>\w+)\s*\(\s*(?P<client_stream>stream\s+)?(?P<input>[\w.]+)\s*\)"
    r"\s*returns\s*\(\s*(?P<server_stream>stream\s+)?(?P<output>[\w.]+)\s*\))",
    re.MULTILINE,
)


@cache
def _descriptor_set() -> FileDescriptorSet:
    # The Python contracts package ships generated modules, not a standalone descriptor set.
    descriptor_set = FileDescriptorSet()
    seen: set[str] = set()

    def add(descriptor: FileDescriptor) -> None:
        if descriptor.name in seen:
            return
        seen.add(descriptor.name)
        for dependency in descriptor.dependencies:
            add(dependency)
        descriptor.CopyToProto(descriptor_set.file.add())

    modules = walk_packages(cratis_chronicle_contracts.__path__, prefix=f"{cratis_chronicle_contracts.__name__}.")
    for name in (module.name for module in modules if module.name.endswith("_pb2")):
        add(import_module(name).DESCRIPTOR)
    return descriptor_set


def _protocol_version() -> str:
    try:
        return version("cratis-chronicle-contracts").partition("+")[0]
    except PackageNotFoundError:
        return ""


async def check_compatibility(
    stub: clients_pb2_grpc.ConnectionServiceStub, *, endpoint: str, client_type: str, client_version: str
) -> frozenset[str] | None:
    """Return the advertised capabilities, or None if the kernel could not be checked."""
    client_version = client_version.partition("+")[0]
    protocol_version = _protocol_version()
    request = clients_pb2.CompatibilityRequest(
        ClientType=client_type,
        ClientVersion=client_version,
        ProtocolVersion=protocol_version,
        DescriptorSet=_descriptor_set().SerializeToString(),
    )
    try:
        response = await stub.CheckCompatibility(request)
    except grpc.aio.AioRpcError as error:
        if error.code() == grpc.StatusCode.UNIMPLEMENTED:
            response = await _check_legacy_schema(stub)
        else:
            log = _LOGGER.debug if error.code() == grpc.StatusCode.UNAVAILABLE else _LOGGER.warning
            log("Could not ask the kernel to check compatibility (%s)", error.code().name)
            return None

    if not response.IsCompatible:
        _LOGGER.error("The kernel at %s is incompatible with this client", endpoint)
        raise IncompatibleServerError(
            _incompatibility_message(endpoint, request, response),
            endpoint=endpoint,
            incompatibilities=response.Incompatibilities,
        )
    return frozenset(response.Capabilities)


def _incompatibility_message(
    endpoint: str, request: clients_pb2.CompatibilityRequest, response: clients_pb2.CompatibilityResponse
) -> str:
    message = [
        f"The Chronicle server at {endpoint} does not serve the contracts this client expects.",
        f"Client: {request.ClientVersion} ({request.ClientType}), protocol {request.ProtocolVersion or 'unknown'}",
        f"Server: {response.ServerVersion or 'unknown'}, protocol {response.ServerProtocolVersion or 'unknown'}",
        *(f"  - {problem}" for problem in response.Incompatibilities),
    ]
    client_major = request.ProtocolVersion.partition(".")[0]
    server_major = response.ServerProtocolVersion.partition(".")[0]
    if client_major.isdecimal() and server_major.isdecimal():
        if int(client_major) < int(server_major):
            message.append(f"Upgrade the client to a {server_major}.x release.")
        elif int(client_major) > int(server_major):
            message.append(f"Upgrade the server to a {client_major}.x release, or pin the client to {server_major}.x.")
        else:
            message.append("Client and server report the same protocol major. Report this as a Chronicle defect.")
    return "\n".join(message)


async def _check_legacy_schema(stub: clients_pb2_grpc.ConnectionServiceStub) -> clients_pb2.CompatibilityResponse:
    try:
        schema = await stub.GetDescriptorSet(Empty())
    except grpc.aio.AioRpcError as error:
        _LOGGER.warning("Could not retrieve the kernel's legacy schema (%s)", error.code().name)
        return clients_pb2.CompatibilityResponse(IsCompatible=True)

    problems = _legacy_incompatibilities(schema.SchemaDefinition)
    return clients_pb2.CompatibilityResponse(IsCompatible=not problems, Incompatibilities=problems)


def _parse_legacy_services(schema: str) -> dict[str, dict[str, _MethodSignature]]:
    package = service = ""
    services: dict[str, dict[str, _MethodSignature]] = {}
    for entry in _SCHEMA_ENTRY.finditer(schema):
        if entry["package"]:
            package = entry["package"]
        elif entry["service"]:
            service = _qualify(package, entry["service"])
            services[service] = {}
        elif service:
            services[service][entry["method"]] = (
                _qualify(package, entry["input"]),
                _qualify(package, entry["output"]),
                bool(entry["client_stream"]),
                bool(entry["server_stream"]),
            )

    return services


def _legacy_incompatibilities(schema: str) -> list[str]:
    services = _parse_legacy_services(schema)
    local_services = {
        _qualify(file.package, service.name): {
            method.name: (method.input_type, method.output_type, method.client_streaming, method.server_streaming)
            for method in service.method
        }
        for file in _descriptor_set().file
        for service in file.service
    }
    # Its absence is what triggered the legacy check, so it is not required here.
    local_services.get(".Cratis.Chronicle.Contracts.Clients.ConnectionService", {}).pop("CheckCompatibility", None)
    return [
        problem
        for name, methods in local_services.items()
        for problem in _legacy_service_incompatibilities(name[1:], methods, services.get(name))
    ]


def _legacy_service_incompatibilities(
    name: str, methods: dict[str, _MethodSignature], remote_methods: dict[str, _MethodSignature] | None
) -> list[str]:
    if remote_methods is None:
        return [f"Service {name} is missing"]
    problems = []
    for method, expected in methods.items():
        actual = remote_methods.get(method)
        if actual is None:
            problems.append(f"Method {name}.{method} is missing")
        elif actual != expected:
            problems.append(f"Method {name}.{method} has an incompatible signature")
    return problems


def _qualify(package: str, name: str) -> str:
    if name.startswith("."):
        return name
    return f".{package}.{name}" if package else f".{name}"
