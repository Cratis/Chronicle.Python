# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Python client for Cratis Chronicle."""

from importlib.metadata import PackageNotFoundError, version

from .artifacts import Artifacts
from .branches import (
    Branch,
    Branches,
    BranchesNotSupportedError,
    BranchLease,
    BranchNotFoundError,
    BranchReference,
    BranchStatus,
    InvalidBranchLeaseError,
    InvalidRehearsalNameError,
    is_valid_rehearsal_name,
    runs_in_branch,
)
from .client import ChronicleClient
from .concepts import concept
from .connection_string import (
    DEFAULT_PORT,
    DEVELOPMENT_CLIENT_ID,
    DEVELOPMENT_CLIENT_SECRET,
    AmbiguousAuthenticationError,
    ChronicleConnectionOptions,
    ConnectionStringError,
    IncompleteCredentialsError,
    InvalidCredentialsEncodingError,
    InvalidHostError,
    InvalidPortError,
    MalformedConnectionStringError,
    MissingHostError,
    UnsupportedOptionError,
    UnsupportedSchemeError,
    parse_connection_string,
)
from .constraints import ConstraintBuilder, constraint
from .correlation import causation, correlation, identity
from .errors import (
    ChronicleCommandError,
    ChronicleConnectionError,
    ChronicleError,
    IncompatibleServerError,
    InsecureTransportError,
    InvalidArtifactError,
    TokenAuthorizationError,
    TokenError,
    TokenRequestError,
    TokenResponseError,
    UnknownEventTypeError,
)
from .event_sequences import (
    EVENT_LOG,
    AppendFailedError,
    AppendManyResult,
    AppendOutcome,
    AppendResult,
    ConcurrencyScope,
    ConcurrencyViolation,
    ConstraintViolation,
    EventLog,
    EventSequence,
    EventSequenceNumber,
    IdempotencyConflictReason,
    IdempotencyKeyConflict,
)
from .event_sources import (
    ConcurrencyDimensions,
    ConflictingEventSourceRoutingError,
    EventSourceDefinition,
    EventSources,
    EventStreamDefinition,
    InvalidEventSourceDefinitionError,
    Routed,
    UnknownEventSourceError,
    UnknownEventStreamError,
    event_source,
)
from .event_store import DEFAULT_NAMESPACE, EventStore
from .events import AppendedEvent, Causation, EventContext, EventGenerationDelivery, EventType, Identity, event_type
from .external_services import ExternalServiceBuilder
from .http_transport import HttpResponse, StreamFormTransport, TokenTransport
from .observers import (
    FailedPartition,
    FailedPartitionAttempt,
    FailureKind,
    FastForwardOutcome,
    FastForwardResult,
    ObserverRunningState,
    Observers,
    ObserverState,
    PartitionRetryOutcome,
)
from .projections import ProjectionBuilder, ProjectionRegistrationError, projection
from .reactors import reactor
from .read_models import ReadModelChangeset, ReadModelChangeType, ReadModelSnapshot, read_model
from .reducers import reducer
from .tags import NamedTag, tag
from .tls import TlsTrust, is_loopback_host, resolve_tls_trust
from .token_provider import DEFAULT_TOKEN_LIFETIME_SECONDS, OAuthTokenProvider

try:
    __version__ = version("cratis-chronicle")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "DEFAULT_TOKEN_LIFETIME_SECONDS",
    "HttpResponse",
    "InsecureTransportError",
    "OAuthTokenProvider",
    "StreamFormTransport",
    "TlsTrust",
    "TokenAuthorizationError",
    "TokenError",
    "TokenRequestError",
    "TokenResponseError",
    "TokenTransport",
    "is_loopback_host",
    "resolve_tls_trust",
    "DEFAULT_NAMESPACE",
    "DEFAULT_PORT",
    "DEVELOPMENT_CLIENT_ID",
    "DEVELOPMENT_CLIENT_SECRET",
    "EVENT_LOG",
    "AmbiguousAuthenticationError",
    "AppendFailedError",
    "AppendManyResult",
    "AppendOutcome",
    "AppendResult",
    "AppendedEvent",
    "Artifacts",
    "Branch",
    "BranchLease",
    "BranchNotFoundError",
    "BranchReference",
    "BranchStatus",
    "Branches",
    "BranchesNotSupportedError",
    "Causation",
    "ChronicleClient",
    "ChronicleCommandError",
    "ChronicleConnectionError",
    "ChronicleConnectionOptions",
    "ChronicleError",
    "ConcurrencyDimensions",
    "ConcurrencyScope",
    "ConcurrencyViolation",
    "ConflictingEventSourceRoutingError",
    "ConnectionStringError",
    "ConstraintBuilder",
    "ExternalServiceBuilder",
    "ConstraintViolation",
    "EventContext",
    "EventGenerationDelivery",
    "EventLog",
    "EventSequence",
    "EventSequenceNumber",
    "EventSourceDefinition",
    "EventSources",
    "EventStore",
    "EventStreamDefinition",
    "EventType",
    "FailedPartition",
    "FailedPartitionAttempt",
    "FailureKind",
    "FastForwardOutcome",
    "FastForwardResult",
    "IdempotencyConflictReason",
    "IdempotencyKeyConflict",
    "Identity",
    "IncompatibleServerError",
    "IncompleteCredentialsError",
    "InvalidArtifactError",
    "InvalidBranchLeaseError",
    "InvalidRehearsalNameError",
    "InvalidCredentialsEncodingError",
    "InvalidEventSourceDefinitionError",
    "InvalidHostError",
    "InvalidPortError",
    "MalformedConnectionStringError",
    "MissingHostError",
    "NamedTag",
    "ObserverRunningState",
    "ObserverState",
    "Observers",
    "PartitionRetryOutcome",
    "ProjectionBuilder",
    "ProjectionRegistrationError",
    "ReadModelChangeType",
    "ReadModelChangeset",
    "ReadModelSnapshot",
    "Routed",
    "UnknownEventSourceError",
    "UnknownEventStreamError",
    "UnknownEventTypeError",
    "UnsupportedOptionError",
    "UnsupportedSchemeError",
    "__version__",
    "causation",
    "concept",
    "constraint",
    "correlation",
    "event_source",
    "event_type",
    "identity",
    "is_valid_rehearsal_name",
    "parse_connection_string",
    "projection",
    "reactor",
    "read_model",
    "reducer",
    "runs_in_branch",
    "tag",
]
