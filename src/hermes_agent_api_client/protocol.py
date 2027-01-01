"""Wire validation and safe failures for the Hermes API boundary."""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, ClassVar, Literal, Never, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

from .models import (
    ApprovalBoundary,
    ApprovalBoundaryMounts,
    ApprovalBoundaryNetwork,
    ApprovalChoice,
    ApprovalEffect,
    ApprovalFileDiff,
    ApprovalJob,
    ApprovalRequestEvent,
    FailureCategory,
    HermesCapabilities,
    HermesToolset,
    HermesToolsets,
    UnreadableApprovalEvent,
    UnreadableApprovalReason,
    _require_lifecycle_text,  # pyright: ignore[reportPrivateUsage]
    _require_path_segment,  # pyright: ignore[reportPrivateUsage]
)


def _validate_error_metadata(
    category: object,
    status_code: object,
    retryable: object,
) -> None:
    """Reject unsafe or incorrectly typed public exception metadata."""
    if not isinstance(category, FailureCategory):
        raise TypeError
    if status_code is not None and (
        isinstance(status_code, bool) or not isinstance(status_code, int)
    ):
        raise TypeError
    if not isinstance(retryable, bool):
        raise TypeError


def _validate_status_code(status_code: object) -> None:
    """Require a real integer rather than a boolean or lookalike."""
    if isinstance(status_code, bool) or not isinstance(status_code, int):
        raise TypeError


def _validate_transient(transient: object) -> None:
    """Require an explicit real boolean transport classification."""
    if not isinstance(transient, bool):
        raise TypeError


@dataclass(frozen=True, slots=True, repr=False)
class HermesContractError(Exception):
    """Catchable safe base for failures at the public Hermes boundary."""

    category: FailureCategory
    status_code: int | None
    retryable: bool

    def __post_init__(self) -> None:
        """Initialize the exception with a metadata-only safe message."""
        _validate_error_metadata(self.category, self.status_code, self.retryable)
        Exception.__init__(self, self._safe_message())

    def _safe_message(self) -> str:
        """Build a deterministic message without private upstream details."""
        status = "none" if self.status_code is None else str(self.status_code)
        retryable = str(self.retryable).lower()
        return (
            f"Hermes {self.category.value} failure "
            f"(status={status}, retryable={retryable})"
        )

    def __str__(self) -> str:
        """Return the safe public failure message."""
        return self._safe_message()

    def __repr__(self) -> str:
        """Return safe structured metadata for debugging."""
        return (
            f"{type(self).__name__}(category={self.category.value!r}, "
            f"status_code={self.status_code!r}, retryable={self.retryable!r})"
        )


class HermesProtocolError(HermesContractError):
    """An invalid or unsupported Hermes protocol value."""

    __slots__ = ()

    def __init__(self) -> None:
        """Initialize a deterministic non-retryable protocol failure."""
        super().__init__(
            category=FailureCategory.PROTOCOL,
            status_code=None,
            retryable=False,
        )


class HermesIdentityError(HermesProtocolError):
    """A capability document does not identify a Hermes Agent endpoint."""

    __slots__ = ()


class HermesCapabilityError(HermesProtocolError):
    """A Hermes endpoint lacks required Chat Completions support."""

    __slots__ = ()


class _CapabilityFailureKind(StrEnum):
    IDENTITY = "identity"
    CAPABILITY = "capability"
    PROTOCOL = "protocol"


_MISSING_JSON_MEMBER = object()


@dataclass(frozen=True, slots=True)
class _JsonObjectPairs:
    """One JSON object whose ordered members retain duplicate-name evidence."""

    pairs: tuple[tuple[str, object], ...]


@dataclass(frozen=True, slots=True)
class _TerminalMetadata:
    """Sanitized root-Hermes lifecycle facts with explicit presence state."""

    root_present: bool
    completed: object = _MISSING_JSON_MEMBER
    failed: object = _MISSING_JSON_MEMBER
    partial: object = _MISSING_JSON_MEMBER
    error_code: object = _MISSING_JSON_MEMBER


@dataclass(frozen=True, slots=True)
class _ProjectedChatChunk:
    """Materialized chat data paired with sanitized terminal metadata."""

    document: dict[str, object]
    terminal_metadata: _TerminalMetadata


def _json_object_pairs_hook(  # pyright: ignore[reportUnusedFunction]
    pairs: list[tuple[str, object]],
) -> _JsonObjectPairs:
    """Keep one decoded JSON object distinct from arrays and ordinary mappings."""
    return _JsonObjectPairs(tuple(pairs))


class _DuplicateJsonMemberError(Exception):
    """One materialized JSON object carried the same member name twice."""


type _JsonProjector = Callable[[object], object]


def _materialize_json_value(value: object) -> object:
    """Recursively convert private pair nodes into ordinary JSON containers."""
    if isinstance(value, _JsonObjectPairs):
        materialized: dict[str, object] = {}
        for key, member_value in value.pairs:
            if key in materialized:
                raise _DuplicateJsonMemberError
            materialized[key] = _materialize_json_value(member_value)
        return materialized
    if isinstance(value, list):
        items = cast("list[object]", value)
        return [_materialize_json_value(item) for item in items]
    return value


def _has_duplicate_member(value: _JsonObjectPairs, member_name: str) -> bool:
    """Report whether one exact object member occurs more than once."""
    found = False
    for name, _ in value.pairs:
        if name != member_name:
            continue
        if found:
            return True
        found = True
    return False


def _last_member_value(value: _JsonObjectPairs, member_name: str) -> object:
    """Return the last value for an additive-compatible object member."""
    result: object = _MISSING_JSON_MEMBER
    for name, member_value in value.pairs:
        if name == member_name:
            result = member_value
    return result


_TOOL_PROGRESS_MEMBERS = frozenset(("toolCallId", "tool", "status"))
_TOOLSET_LISTING_MEMBERS = frozenset(("object", "platform", "data"))
_TOOLSET_MEMBERS = frozenset(("name", "enabled", "configured", "tools"))
_CHAT_CHUNK_MEMBERS = frozenset(("choices", "usage"))
_CHOICE_MEMBERS = frozenset(("delta", "finish_reason"))
_DELTA_MEMBERS = frozenset(("role", "content"))
_USAGE_MEMBERS = frozenset(("prompt_tokens", "completion_tokens", "total_tokens"))
_TERMINAL_METADATA_MEMBERS = frozenset(("completed", "failed", "partial", "error_code"))

_PROJECTION_FAILURE = object()


def _materialize_member(value: object) -> object:
    """Materialize one approved leaf or report an input-free projection failure."""
    try:
        return _materialize_json_value(value)
    except (RecursionError, _DuplicateJsonMemberError):
        return _PROJECTION_FAILURE


def _project_approved_members(
    value: _JsonObjectPairs,
    approved: frozenset[str],
    nested: Mapping[str, _JsonProjector] | None = None,
) -> object:
    """Project unique approved members and discard every additive member.

    Duplicate names are refused only on approved paths: a repeated name inside
    additive data the wire models ignore never reaches this projection at all.
    """
    projected: dict[str, object] = {}
    for name, member_value in value.pairs:
        if name not in approved:
            continue
        if name in projected:
            return _PROJECTION_FAILURE
        project = None if nested is None else nested.get(name)
        member = (
            _materialize_member(member_value)
            if project is None
            else project(member_value)
        )
        if member is _PROJECTION_FAILURE:
            return _PROJECTION_FAILURE
        projected[name] = member
    return projected


def _project_nested_object(value: object, approved: frozenset[str]) -> object:
    """Project one approved sub-object, leaving other shapes to the wire model."""
    if not isinstance(value, _JsonObjectPairs):
        return _materialize_member(value)
    return _project_approved_members(value, approved)


def _project_choice_element(value: object) -> object:
    """Project one approved choices element and its approved delta."""
    if not isinstance(value, _JsonObjectPairs):
        return _materialize_member(value)
    return _project_approved_members(
        value,
        _CHOICE_MEMBERS,
        {"delta": lambda member: _project_nested_object(member, _DELTA_MEMBERS)},
    )


def _project_array(value: object, project: _JsonProjector) -> object:
    """Project one approved array element-wise."""
    if not isinstance(value, list):
        return _materialize_member(value)
    projected: list[object] = []
    for item in cast("list[object]", value):
        element = project(item)
        if element is _PROJECTION_FAILURE:
            return _PROJECTION_FAILURE
        projected.append(element)
    return projected


_CHAT_CHUNK_NESTED: Mapping[str, _JsonProjector] = {
    "choices": lambda value: _project_array(value, _project_choice_element),
    "usage": lambda value: _project_nested_object(value, _USAGE_MEMBERS),
}


_TOOLSET_LISTING_NESTED: Mapping[str, _JsonProjector] = {
    "data": lambda value: _project_array(
        value,
        lambda item: _project_nested_object(item, _TOOLSET_MEMBERS),
    ),
}


def _project_terminal_metadata(value: object) -> _TerminalMetadata | None:
    """Validate and retain only approved root-Hermes lifecycle facts."""
    if value is _MISSING_JSON_MEMBER:
        return _TerminalMetadata(root_present=False)
    if not isinstance(value, _JsonObjectPairs):
        return None

    projected: dict[str, object] = {}
    for name, member_value in value.pairs:
        if name not in _TERMINAL_METADATA_MEMBERS:
            continue
        if name in projected:
            return None
        if name == "error_code":
            try:
                projected[name] = _require_lifecycle_text(member_value)
            except ValueError:
                return None
        else:
            if type(member_value) is not bool:
                return None
            projected[name] = member_value
    return _TerminalMetadata(root_present=True, **projected)


def _project_tool_progress_object(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> dict[str, object] | None:
    """Project unique approved progress members and discard all additive data."""
    if not isinstance(value, _JsonObjectPairs):
        return None

    projected = _project_approved_members(value, _TOOL_PROGRESS_MEMBERS)
    if projected is _PROJECTION_FAILURE:
        return None
    return cast("dict[str, object]", projected)


_APPROVAL_CHOICES: Mapping[str, ApprovalChoice] = {
    choice.value: choice for choice in ApprovalChoice
}


def _project_approval_choices(value: object) -> object:
    """Keep the offered one-use answers and drop every other array element.

    A value that is not an array is left for the event model to refuse.
    """
    if not isinstance(value, tuple):
        return value
    return tuple(
        _APPROVAL_CHOICES[item]
        for item in cast("tuple[object, ...]", value)
        if isinstance(item, str) and item in _APPROVAL_CHOICES
    )


# The approval members this client reads, by the dotted path of their object.
# Array items share the path of their array.
_APPROVAL_MEMBERS: Mapping[str, frozenset[str]] = {
    "": frozenset(
        (
            "run_id",
            "request_id",
            "execution_generation",
            "description",
            "choices",
            "approval_kind",
            "command",
            "why",
            "effect",
            "file_diff",
            "jobs",
            "runs_on",
            "boundary",
            "edit",
            "timeout_s",
        )
    ),
    "effect": frozenset(ApprovalEffect.model_fields),
    "file_diff": frozenset(ApprovalFileDiff.model_fields),
    "jobs": frozenset(ApprovalJob.model_fields),
    "boundary": frozenset(ApprovalBoundary.model_fields),
    "boundary.mounts": frozenset(ApprovalBoundaryMounts.model_fields),
    "boundary.network": frozenset(ApprovalBoundaryNetwork.model_fields),
}
# Hermes types these members as nullable, so null carries no more than omission.
_APPROVAL_NULL_IS_OMITTED = frozenset(
    (
        "approval_kind",
        "command",
        "why",
        "effect",
        "file_diff",
        "jobs",
        "runs_on",
        "boundary",
        "boundary.mounts.paths",
        "edit",
        "timeout_s",
    )
)
# Known top-level members that hold nothing a person needs to see.
_APPROVAL_IGNORED_MEMBERS = frozenset(
    (
        "event",
        "timestamp",
        "session_id",
        "pattern_key",
        "pattern_keys",
        "allow_session",
        "allow_permanent",
        "smart_denied",
        "rule_proposal",
        "optional",
        "created_at",
        "deadline_at",
        "remaining_s",
    )
)
_MAX_UNRECOGNISED_NAMES = 50
_MAX_UNRECOGNISED_NAME_LENGTH = 128
# Indentation multiplies nested data, so the rendered edit has its own limit.
_MAX_EDIT_JSON_CHARS = 8_388_608


def _member_path(path: str, name: str) -> str:
    """Name one member by its dotted path from the top of the request."""
    return f"{path}.{name}" if path else name


def _project_approval_value(value: object, path: str) -> object:
    """Keep the members read at this path, and turn arrays into tuples.

    An object at any other path stays a pair node, which no text or number field
    accepts. A repeated member is ambiguous, so it refuses the whole request.
    """
    if isinstance(value, list):
        items = cast("list[object]", value)
        return tuple([_project_approval_value(item, path) for item in items])
    if not isinstance(value, _JsonObjectPairs) or path not in _APPROVAL_MEMBERS:
        return value
    projected: dict[str, object] = {}
    for name, member_value in value.pairs:
        if name not in _APPROVAL_MEMBERS[path]:
            continue
        if name in projected:
            raise _DuplicateJsonMemberError
        projected[name] = _project_approval_value(
            member_value, _member_path(path, name)
        )
    return {
        name: member
        for name, member in projected.items()
        if member is not None
        or _member_path(path, name) not in _APPROVAL_NULL_IS_OMITTED
    }


def _unrecognised_approval_members(value: object, path: str) -> Iterator[str]:
    """Yield the dotted name of each member that is neither read nor ignored."""
    if isinstance(value, list):
        for item in cast("list[object]", value):
            yield from _unrecognised_approval_members(item, path)
    if not isinstance(value, _JsonObjectPairs):
        return
    for name, member_value in value.pairs:
        dotted = _member_path(path, name)
        if name not in _APPROVAL_MEMBERS[path]:
            if path or name not in _APPROVAL_IGNORED_MEMBERS:
                yield dotted
        elif dotted in _APPROVAL_MEMBERS:
            yield from _unrecognised_approval_members(member_value, dotted)


def _clean_member_name(name: str) -> str:
    """Bound one member name and replace what cannot be shown or encoded."""
    return "".join(
        "\N{REPLACEMENT CHARACTER}"
        if unicodedata.category(char) in {"Cc", "Cs"}
        else char
        for char in name[:_MAX_UNRECOGNISED_NAME_LENGTH]
    )


def _unrecognised_approval_fields(value: object) -> tuple[str, ...]:
    """List bounded unrecognised names, marking any that did not fit."""
    distinct = set(_unrecognised_approval_members(value, ""))
    names = sorted(map(_clean_member_name, distinct))
    if len(names) > _MAX_UNRECOGNISED_NAMES:
        names[_MAX_UNRECOGNISED_NAMES:] = ["..."]
    return tuple(names)


def _render_approval_edit(value: object) -> str | None:
    """Render one edit object as complete indented JSON, or report a failure."""
    if not isinstance(value, _JsonObjectPairs):
        return None
    encoder = json.JSONEncoder(ensure_ascii=False, indent=2)
    parts: list[str] = []
    size = 0
    for part in encoder.iterencode(_materialize_json_value(value)):
        size += len(part)
        if size > _MAX_EDIT_JSON_CHARS:
            return None
        parts.append(part)
    return "".join(parts)


def _project_approval_request_object(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> dict[str, object] | None:
    """Project the members an approval event shows, and name all other members."""
    if not isinstance(value, _JsonObjectPairs):
        return None
    try:
        projected = cast("dict[str, object]", _project_approval_value(value, ""))
        projected["unrecognised_fields"] = _unrecognised_approval_fields(value)
        if "edit" in projected:
            projected["edit_json"] = _render_approval_edit(projected.pop("edit"))
            if projected["edit_json"] is None:
                return None
    except (RecursionError, _DuplicateJsonMemberError):
        return None
    # A null identifier is malformed: only omission means that there is none.
    if any(projected.get(name, "") is None for name in _APPROVAL_IDENTIFIERS):
        return None
    if "approval_kind" in projected:
        projected["kind"] = projected.pop("approval_kind")
    projected["choices"] = _project_approval_choices(projected.get("choices"))
    return projected


def _require_execution_generation(value: object) -> int:
    """Require an exact non-negative integer without retaining rejected values."""
    if type(value) is not int or value < 0:
        raise ValueError
    return value


_APPROVAL_IDENTIFIERS: Mapping[str, Callable[[object], object]] = {
    "run_id": _require_path_segment,
    "request_id": _require_path_segment,
    "execution_generation": _require_execution_generation,
}


def _unreadable_approval(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> UnreadableApprovalEvent:
    """Report a malformed approval with each identifier that is safe to use."""
    identifiers: dict[str, object] = {}
    if isinstance(value, _JsonObjectPairs):
        for name, require in _APPROVAL_IDENTIFIERS.items():
            if _has_duplicate_member(value, name):
                continue
            try:
                identifiers[name] = require(_last_member_value(value, name))
            except ValueError:
                continue
    return UnreadableApprovalEvent.model_validate(
        {"reason": UnreadableApprovalReason.MALFORMED, **identifiers}
    )


def _project_chat_chunk_object(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> _ProjectedChatChunk | None:
    """Project terminal facts and the unique approved chat members."""
    if not isinstance(value, _JsonObjectPairs):
        return None
    if _has_duplicate_member(value, "hermes"):
        return None

    terminal_metadata = _project_terminal_metadata(_last_member_value(value, "hermes"))
    if terminal_metadata is None:
        return None

    projected = _project_approved_members(
        value,
        _CHAT_CHUNK_MEMBERS,
        _CHAT_CHUNK_NESTED,
    )
    if projected is _PROJECTION_FAILURE:
        return None
    return _ProjectedChatChunk(
        document=cast("dict[str, object]", projected),
        terminal_metadata=terminal_metadata,
    )


def _raise_capability_failure(kind: _CapabilityFailureKind) -> Never:
    """Raise the exact safe capability failure from an input-free frame."""
    if kind is _CapabilityFailureKind.IDENTITY:
        raise HermesIdentityError
    if kind is _CapabilityFailureKind.CAPABILITY:
        raise HermesCapabilityError
    raise HermesProtocolError


class HermesAuthenticationError(HermesContractError):
    """A bearer credential was rejected by the Hermes server."""

    __slots__ = ()

    def __init__(self, *, status_code: int | None = None) -> None:
        """Initialize a deterministic non-retryable authentication failure."""
        super().__init__(
            category=FailureCategory.AUTHENTICATION,
            status_code=status_code,
            retryable=False,
        )


class HermesHttpStatusError(HermesContractError):
    """A non-authentication HTTP status rejected a Hermes operation."""

    __slots__ = ()

    def __init__(self, *, status_code: int) -> None:
        """Initialize an HTTP failure using the stable retryability matrix."""
        _validate_status_code(status_code)
        super().__init__(
            category=FailureCategory.HTTP_STATUS,
            status_code=status_code,
            retryable=(
                status_code == _RATE_LIMIT_STATUS
                or _SERVER_ERROR_MIN <= status_code <= _SERVER_ERROR_MAX
            ),
        )


class HermesTransportError(HermesContractError):
    """A transient or non-transient failure before protocol validation."""

    __slots__ = ()

    def __init__(self, *, transient: bool) -> None:
        """Initialize a transport failure without retaining private details."""
        _validate_transient(transient)
        super().__init__(
            category=FailureCategory.TRANSPORT,
            status_code=None,
            retryable=transient,
        )


_RATE_LIMIT_STATUS = 429
_SERVER_ERROR_MIN = 500
_SERVER_ERROR_MAX = 599


class _WireModel(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="ignore",
        frozen=True,
        strict=True,
    )


class _AuthWire(_WireModel):
    type: Literal["bearer"]
    required: Literal[True]

    @field_validator("required", mode="before")
    @classmethod
    def _require_boolean_true(cls, value: object) -> object:
        if value is not True:
            raise ValueError
        return value


class _FeaturesWire(_WireModel):
    chat_completions: Literal[True]
    chat_completions_streaming: Literal[True]

    @field_validator(
        "chat_completions",
        "chat_completions_streaming",
        mode="before",
    )
    @classmethod
    def _require_boolean_true(cls, value: object) -> object:
        if value is not True:
            raise ValueError
        return value


class _CapabilitiesWire(_WireModel):
    object: Literal["hermes.api_server.capabilities"]
    platform: Literal["hermes-agent"]
    model: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    auth: _AuthWire
    features: _FeaturesWire

    @field_validator("model")
    @classmethod
    def _reject_whitespace_only_model(cls, value: str) -> str:
        if not value.strip():
            raise ValueError
        return value


type _NonNegativeInteger = Annotated[int, Field(ge=0)]


class _ToolProgressWire(_WireModel):
    tool_call_id: str = Field(alias="toolCallId")
    tool: str
    status: Literal["running", "completed"]

    @field_validator("tool_call_id", "tool", mode="before")
    @classmethod
    def _require_exact_lifecycle_text(cls, value: object) -> str:
        return _require_lifecycle_text(value)


class _ToolsetWire(_WireModel):
    name: str
    enabled: bool
    configured: bool
    tools: list[str]


class _ToolsetListingWire(_WireModel):
    object: Literal["list"]
    platform: Literal["api_server"]
    data: list[_ToolsetWire]


class _DeltaWire(_WireModel):
    role: Literal["assistant"] | None = None
    content: str | None = None


class _ChoiceWire(_WireModel):
    delta: _DeltaWire
    finish_reason: Literal["stop", "length", "cancelled", "error"] | None


class _UsageWire(_WireModel):
    prompt_tokens: _NonNegativeInteger
    completion_tokens: _NonNegativeInteger
    total_tokens: _NonNegativeInteger


class _ChatChunkWire(_WireModel):
    choices: Annotated[list[_ChoiceWire], Field(min_length=1, max_length=1)]
    usage: _UsageWire | None = None


_MAPPING_ACCESS_FAILURE = object()
_STRING_COMPARISON_FAILURE = object()


def _safe_mapping_get(mapping: Mapping[object, object], key: str) -> object:
    """Read one mapping value or return an input-independent sentinel."""
    try:
        return mapping.get(key)
    except Exception:  # noqa: BLE001 - hostile mappings reduce to safe metadata
        return _MAPPING_ACCESS_FAILURE


def _safe_exact_string_match(value: object, expected: str) -> object:
    """Compare one string or return an input-independent failure sentinel."""
    if not isinstance(value, str):
        return False
    try:
        return value == expected
    except Exception:  # noqa: BLE001 - hostile strings reduce to safe metadata
        return _STRING_COMPARISON_FAILURE


def _classify_capability_identity(
    document: Mapping[object, object],
) -> _CapabilityFailureKind | None:
    """Classify the required identity discriminators in wire order."""
    object_value = _safe_mapping_get(document, "object")
    if object_value is _MAPPING_ACCESS_FAILURE:
        return _CapabilityFailureKind.PROTOCOL
    object_matches = _safe_exact_string_match(
        object_value,
        "hermes.api_server.capabilities",
    )
    if object_matches is _STRING_COMPARISON_FAILURE:
        return _CapabilityFailureKind.PROTOCOL
    if object_matches is not True:
        return _CapabilityFailureKind.IDENTITY

    platform_value = _safe_mapping_get(document, "platform")
    if platform_value is _MAPPING_ACCESS_FAILURE:
        return _CapabilityFailureKind.PROTOCOL
    platform_matches = _safe_exact_string_match(platform_value, "hermes-agent")
    if platform_matches is _STRING_COMPARISON_FAILURE:
        return _CapabilityFailureKind.PROTOCOL
    return None if platform_matches is True else _CapabilityFailureKind.IDENTITY


def _classify_required_chat_support(
    document: Mapping[object, object],
) -> tuple[Mapping[object, object] | None, _CapabilityFailureKind | None]:
    """Return mapping-valued features or the safe required-chat failure."""
    features = _safe_mapping_get(document, "features")
    if features is _MAPPING_ACCESS_FAILURE:
        return (None, _CapabilityFailureKind.PROTOCOL)
    if not isinstance(features, Mapping):
        return (None, _CapabilityFailureKind.CAPABILITY)

    feature_values = cast("Mapping[object, object]", features)
    chat_completions = _safe_mapping_get(feature_values, "chat_completions")
    if chat_completions is _MAPPING_ACCESS_FAILURE:
        return (None, _CapabilityFailureKind.PROTOCOL)
    if chat_completions is not True:
        return (None, _CapabilityFailureKind.CAPABILITY)
    return (feature_values, None)


def _normalize_capability_mapping(
    document: Mapping[object, object],
    features: Mapping[object, object],
) -> dict[object, object] | None:
    """Copy known mappings for Pydantic without leaking mapping failures."""
    try:
        normalized = dict(document)
        auth = normalized.get("auth")
        if isinstance(auth, Mapping):
            normalized["auth"] = dict(cast("Mapping[object, object]", auth))
        normalized["features"] = dict(features)
    except Exception:  # noqa: BLE001 - hostile mappings reduce to safe metadata
        return None
    return normalized


def _parse_capabilities(
    value: object,
) -> tuple[HermesCapabilities | None, _CapabilityFailureKind | None]:
    """Reduce capability validation into a public value or safe failure kind."""
    if not isinstance(value, Mapping):
        return (None, _CapabilityFailureKind.PROTOCOL)

    document = cast("Mapping[object, object]", value)
    identity_failure = _classify_capability_identity(document)
    if identity_failure is not None:
        return (None, identity_failure)

    features, capability_failure = _classify_required_chat_support(document)
    if capability_failure is not None:
        return (None, capability_failure)
    normalized = _normalize_capability_mapping(
        document,
        cast("Mapping[object, object]", features),
    )
    if normalized is None:
        return (None, _CapabilityFailureKind.PROTOCOL)

    try:
        parsed = _CapabilitiesWire.model_validate(normalized)
        capabilities = HermesCapabilities(
            object=parsed.object,
            platform=parsed.platform,
            model=parsed.model,
            auth_type=parsed.auth.type,
            auth_required=parsed.auth.required,
            chat_completions=parsed.features.chat_completions,
            chat_completions_streaming=parsed.features.chat_completions_streaming,
        )
    except ValidationError:
        return (None, _CapabilityFailureKind.PROTOCOL)
    return (capabilities, None)


def _parse_toolsets(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> HermesToolsets | None:
    """Reduce one toolset listing to its approved facts, or report a failure.

    Display text and envelope members are never retained.
    """
    if not isinstance(value, _JsonObjectPairs):
        return None
    projected = _project_approved_members(
        value,
        _TOOLSET_LISTING_MEMBERS,
        _TOOLSET_LISTING_NESTED,
    )
    if projected is _PROJECTION_FAILURE:
        return None
    try:
        listing = _ToolsetListingWire.model_validate(projected)
        return HermesToolsets(
            toolsets=tuple(
                HermesToolset(
                    name=row.name,
                    enabled=row.enabled,
                    configured=row.configured,
                    tools=tuple(row.tools),
                )
                for row in listing.data
            )
        )
    except ValidationError:
        return None


def _parse_tool_progress(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> _ToolProgressWire | None:
    """Parse tool progress without retaining wire validation details."""
    try:
        return _ToolProgressWire.model_validate(value)
    except ValidationError:
        return None


def _parse_approval_request(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> ApprovalRequestEvent | None:
    """Parse one approval request without retaining wire validation details."""
    try:
        return ApprovalRequestEvent.model_validate(value)
    except ValidationError:
        return None


def _parse_chat_chunk(  # pyright: ignore[reportUnusedFunction]
    value: object,
) -> _ChatChunkWire | None:
    """Parse one chat chunk without retaining wire validation details."""
    try:
        return _ChatChunkWire.model_validate(value)
    except ValidationError:
        return None


def validate_capabilities(value: object) -> HermesCapabilities:
    """Validate the minimum forward-compatible Hermes capability semantics."""
    parsed, failure_kind = _parse_capabilities(value)
    if failure_kind is not None:
        value = None
        parsed = None
        _raise_capability_failure(failure_kind)
    return cast("HermesCapabilities", parsed)
