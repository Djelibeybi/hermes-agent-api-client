"""Immutable public models for the Hermes API boundary."""

from __future__ import annotations

import math
import unicodedata
from enum import StrEnum
from typing import Annotated, ClassVar, cast

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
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


class UnreadableApprovalReason(StrEnum):
    """Why an approval request could not be read."""

    TOO_LARGE = "too_large"
    MALFORMED = "malformed"


_LIFECYCLE_TEXT_MAX = 256
_WINDOWS_DRIVE_PREFIX_LENGTH = 2
_URL_DELIMITERS = frozenset("?#%")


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


class _ApprovalModel(_FrozenModel):
    """Approval data whose text forms never repeat what the server sent.

    Every text field is declared with ``repr=False``, and the text of a validation
    error leaves out the rejected input.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(hide_input_in_errors=True)

    def __setattr__(self, name: str, value: object) -> None:
        """Refuse a change. Pydantic's own refusal would repeat the new value."""
        del value
        raise ValidationError.from_exception_data(
            type(self).__name__,
            [{"type": "frozen_instance", "loc": (name,), "input": None}],
            hide_input=True,
        )


class ApprovalEffect(_ApprovalModel):
    """What a connector call would do, to whom, and as whom.

    ``unreadable`` names the parts that Hermes could not read. ``account`` and
    ``reversible`` are None when Hermes does not know them.
    """

    action: str = Field(repr=False)
    recipients: tuple[str, ...] = Field(repr=False)
    account: str | None = Field(default=None, repr=False)
    reversible: bool | None = None
    unreadable: tuple[str, ...] = Field(repr=False)


class ApprovalFileDiff(_ApprovalModel):
    """A file change that waits for approval.

    ``partial`` means that Hermes left out the middle of a long diff.
    """

    path: str = Field(repr=False)
    diff: str = Field(repr=False)
    partial: bool = False


class ApprovalJob(_ApprovalModel):
    """One job of a batched schedule request, numbered from 1."""

    index: int
    name: str = Field(default="", repr=False)
    summary: str = Field(default="", repr=False)


class ApprovalBoundaryMounts(_ApprovalModel):
    """Which files a command can reach.

    Hermes lists ``paths`` only when ``scope`` is ``listed``. An empty tuple under
    any other scope does not mean that the command can reach no files.
    """

    scope: str = Field(repr=False)
    source: str = Field(repr=False)
    paths: tuple[str, ...] = Field(default=(), repr=False)
    host_access: bool | None = None


class ApprovalBoundaryNetwork(_ApprovalModel):
    """Which network a command can reach, and how Hermes knows."""

    policy: str = Field(repr=False)
    source: str = Field(repr=False)


class ApprovalBoundary(_ApprovalModel):
    """Where a command runs and what it can reach from there."""

    host: str = Field(repr=False)
    availability: str = Field(repr=False)
    mounts: ApprovalBoundaryMounts
    network: ApprovalBoundaryNetwork


type _PathSegment = Annotated[str, BeforeValidator(_require_path_segment)]
type _ExecutionGeneration = Annotated[int, Field(ge=0)]


def _usable_timeout(value: object) -> object:
    """Read a limit that never ends or has already ended as no limit."""
    if type(value) not in {int, float}:
        return value
    try:
        seconds = float(cast("float", value))
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


class ApprovalRequestEvent(_ApprovalModel):
    """A turn that is blocked until a pending tool approval is resolved.

    The identifiers address one exact pending approval, and are None only when
    the server omitted them. All text is what the server sent, complete and
    unaltered, and can contain control, invisible, and text-direction characters.
    ``unrecognised_fields`` names whatever else the server sent, so that a
    consumer can say that the request holds more than it shows. Text forms omit
    the identifiers and all text.
    """

    run_id: _PathSegment = Field(repr=False)
    request_id: _PathSegment | None = Field(default=None, repr=False)
    execution_generation: _ExecutionGeneration | None = Field(default=None, repr=False)
    description: str = Field(repr=False)
    choices: tuple[ApprovalChoice, ...]
    kind: str = Field(default="command", repr=False)
    command: str = Field(default="", repr=False)
    why: str | None = Field(default=None, repr=False)
    effect: ApprovalEffect | None = None
    file_diff: ApprovalFileDiff | None = None
    jobs: tuple[ApprovalJob, ...] = ()
    runs_on: str | None = Field(default=None, repr=False)
    boundary: ApprovalBoundary | None = None
    edit_json: str | None = Field(default=None, repr=False)
    timeout_s: Annotated[float | None, BeforeValidator(_usable_timeout)] = None
    unrecognised_fields: tuple[str, ...] = Field(default=(), repr=False)


class UnreadableApprovalEvent(_ApprovalModel):
    """A turn that is blocked by an approval request this client cannot read.

    Each identifier is set only when it could be read safely. A caller that has
    them can deny the request and read the rest of the turn.
    """

    reason: UnreadableApprovalReason
    run_id: _PathSegment | None = Field(default=None, repr=False)
    request_id: _PathSegment | None = Field(default=None, repr=False)
    execution_generation: _ExecutionGeneration | None = Field(default=None, repr=False)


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
    | UnreadableApprovalEvent
    | UsageEvent
    | KeepaliveEvent
    | TerminalEvent
)
