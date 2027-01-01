"""Typed async client for the Hermes Agent API Server."""

from importlib.metadata import version

from .client import HermesAgentApiClient
from .models import (
    ApprovalBoundary,
    ApprovalBoundaryMounts,
    ApprovalBoundaryNetwork,
    ApprovalChoice,
    ApprovalEffect,
    ApprovalFileDiff,
    ApprovalJob,
    ApprovalRequestEvent,
    AssistantDeltaEvent,
    HermesCapabilities,
    HermesEvent,
    HermesToolset,
    HermesToolsets,
    KeepaliveEvent,
    TerminalEvent,
    TerminalFailureReason,
    TerminalOutcome,
    ToolProgressEvent,
    ToolProgressStatus,
    UnreadableApprovalEvent,
    UnreadableApprovalReason,
    UsageEvent,
)
from .protocol import (
    HermesAuthenticationError,
    HermesCapabilityError,
    HermesContractError,
    HermesHttpStatusError,
    HermesIdentityError,
    HermesProtocolError,
    HermesTransportError,
)

__version__ = version("hermes-agent-api-client")

__all__ = [
    "ApprovalBoundary",
    "ApprovalBoundaryMounts",
    "ApprovalBoundaryNetwork",
    "ApprovalChoice",
    "ApprovalEffect",
    "ApprovalFileDiff",
    "ApprovalJob",
    "ApprovalRequestEvent",
    "AssistantDeltaEvent",
    "HermesAgentApiClient",
    "HermesAuthenticationError",
    "HermesCapabilities",
    "HermesCapabilityError",
    "HermesContractError",
    "HermesEvent",
    "HermesHttpStatusError",
    "HermesIdentityError",
    "HermesProtocolError",
    "HermesToolset",
    "HermesToolsets",
    "HermesTransportError",
    "KeepaliveEvent",
    "TerminalEvent",
    "TerminalFailureReason",
    "TerminalOutcome",
    "ToolProgressEvent",
    "ToolProgressStatus",
    "UnreadableApprovalEvent",
    "UnreadableApprovalReason",
    "UsageEvent",
    "__version__",
]
