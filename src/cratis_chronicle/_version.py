# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Version shared by the package, wire handshake and telemetry scope."""

from importlib.metadata import PackageNotFoundError, version

try:
    CLIENT_VERSION = version("cratis-chronicle")
except PackageNotFoundError:
    CLIENT_VERSION = "0.0.0"
