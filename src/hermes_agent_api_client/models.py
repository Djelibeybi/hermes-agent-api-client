"""Immutable public models for the Hermes API boundary."""

from __future__ import annotations

import unicodedata
from enum import StrEnum
from typing import Annotated, ClassVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)


class _FrozenModel(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True)


class FailureCategory(StrEnum):
    """Stable categories for Hermes contract failures."""

    AUTHENTICATION = "authentication"
    HTTP_STATUS = "http_status"
    TRANSPORT = "transport"
    PROTOCOL = "protocol"


class TerminalOutcome(StrEnum):
    """Terminal outcomes exposed by the Hermes stream contract."""

    SUCCESS = "success"
    LENGTH = "length"
    CANCELLED = "cancelled"
    UPSTREAM_ERROR = "upstream_error"


class ToolProgressStatus(StrEnum):
    """Closed lifecycle states for one Hermes tool invocation."""

    RUNNING = "running"
    COMPLETED = "completed"


class TerminalFailureReason(StrEnum):
    """Safe bounded reasons for a non-success terminal event."""

    OUTPUT_TRUNCATED = "output_truncated"
    ITERATION_BUDGET_EXHAUSTED = "iteration_budget_exhausted"
    AGENT_ERROR = "agent_error"
    UNKNOWN = "unknown"


class ApprovalChoice(StrEnum):
    """One-use answers to a pending tool approval.

    Hermes also offers session-wide and permanent grants. They are left out
    deliberately, so that no caller can widen a single approval.
    """

    ONCE = "once"
    DENY = "deny"


_LIFECYCLE_TEXT_MAX = 256
_WINDOWS_DRIVE_PREFIX_LENGTH = 2
_URL_DELIMITERS = frozenset("?#%")
_DESCRIPTION_CONTROLS = frozenset("\n\t")


def _require_lifecycle_text(value: object) -> str:
    """Require exact bounded visible ASCII without retaining rejected values."""
    if type(value) is not str:
        raise ValueError
    if not 1 <= len(value) <= _LIFECYCLE_TEXT_MAX:
        raise ValueError
    if any(not "!" <= char <= "~" for char in value):
        raise ValueError
    return value


def _has_path_shape(value: str) -> bool:
    """Report whether validated text could address another path."""
    return (
        ".." in value
        or "/" in value
        or "\\" in value
        or (
            len(value) >= _WINDOWS_DRIVE_PREFIX_LENGTH
            and value[0].isalpha()
            and value[1] == ":"
        )
    )


def _require_path_segment(value: object) -> str:
    """Require lifecycle text that stays one unaltered URL path segment."""
    text = _require_lifecycle_text(value)
    if text == "." or _has_path_shape(text) or not _URL_DELIMITERS.isdisjoint(text):
        raise ValueError
    return text


def _require_description(value: str) -> str:
    """Refuse control characters other than newline and tab, without altering text."""
    if any(
        unicodedata.category(char) == "Cc" and char not in _DESCRIPTION_CONTROLS
        for char in value
    ):
        raise ValueError
    return value


_HERMES_MODEL_MAX_LENGTH = 255
type _HermesModelName = Annotated[
    str,
    StringConstraints(min_length=1, max_length=_HERMES_MODEL_MAX_LENGTH),
]


class HermesCapabilities(_FrozenModel):
    """Validated minimum semantics for a supported Hermes server."""

    object: str
    platform: str
    model: _HermesModelName
    auth_type: str
    auth_required: bool
    chat_completions: bool
    chat_completions_streaming: bool

    @field_validator("model")
    @classmethod
    def _reject_whitespace_only_model(cls, value: str) -> str:
        if not value.strip():
            raise ValueError
        return value


_TOOLSET_NAME_MAX_LENGTH = 64


def _reject_unsafe_name_characters(value: str) -> str:
    """Refuse whitespace and control characters in one toolset or tool name."""
    if any(char.isspace() or unicodedata.category(char) == "Cc" for char in value):
        raise ValueError
    return value


type _ToolsetName = Annotated[
    str,
    StringConstraints(min_length=1, max_length=_TOOLSET_NAME_MAX_LENGTH),
    AfterValidator(_reject_unsafe_name_characters),
]


class HermesToolset(_FrozenModel):
    """The state of one toolset and the tools it currently expands to."""

    name: _ToolsetName
    enabled: bool
    configured: bool
    tools: tuple[_ToolsetName, ...]


class HermesToolsets(_FrozenModel):
    """The toolsets a Hermes server reported, in its order.

    Repeated toolset names are kept as received, so callers can detect them.
    """

    toolsets: tuple[HermesToolset, ...]


class AssistantDeltaEvent(_FrozenModel):
    """One ordered piece of assistant-visible text."""

    text: str


class ToolProgressEvent(_FrozenModel):
    """Bounded non-assistant progress metadata for a tool invocation."""

    tool_call_id: str
    tool_name: str
    status: ToolProgressStatus

    @field_validator("tool_call_id", "tool_name", mode="before")
    @classmethod
    def _require_exact_lifecycle_text(cls, value: object) -> str:
        return _require_lifecycle_text(value)


class ApprovalRequestEvent(_FrozenModel):
    """A turn that is blocked until a pending tool approval is resolved.

    The identifiers address one exact pending approval, and are None only when
    the server omitted them. The description is the server's redacted text: it
    is never shortened, and only the stream's event limit bounds it. The command
    and all other details stay on the server. Text forms omit the identifiers
    and the description.
    """

    run_id: str = Field(repr=False)
    request_id: str | None = Field(default=None, repr=False)
    execution_generation: Annotated[int, Field(ge=0)] | None = None
    description: Annotated[str, AfterValidator(_require_description)] = Field(
        repr=False
    )
    choices: tuple[ApprovalChoice, ...]

    @field_validator("run_id", mode="before")
    @classmethod
    def _require_safe_run_id(cls, value: object) -> str:
        return _require_path_segment(value)

    @field_validator("request_id", mode="before")
    @classmethod
    def _require_safe_request_id(cls, value: object) -> str | None:
        return None if value is None else _require_path_segment(value)


class UsageEvent(_FrozenModel):
    """Token usage reported by Hermes for one stream."""

    input_tokens: int
    output_tokens: int
    total_tokens: int


class KeepaliveEvent(_FrozenModel):
    """A comment record that keeps the upstream stream active."""


class TerminalEvent(_FrozenModel):
    """An explicit success or typed non-success stream result."""

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")

    outcome: TerminalOutcome
    partial: bool = False
    failure_reason: TerminalFailureReason | None = None


type HermesEvent = (
    AssistantDeltaEvent
    | ToolProgressEvent
    | ApprovalRequestEvent
    | UsageEvent
    | KeepaliveEvent
    | TerminalEvent
)
