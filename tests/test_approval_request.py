"""Complete approval requests: every field, its limits, and unreadable requests."""

from __future__ import annotations

import json
import logging
import math
import tracemalloc
from typing import TYPE_CHECKING, cast

import httpx
import pytest
from pydantic import BaseModel, ValidationError

from hermes_agent_api_client import (
    ApprovalBoundary,
    ApprovalBoundaryMounts,
    ApprovalBoundaryNetwork,
    ApprovalChoice,
    ApprovalEffect,
    ApprovalFileDiff,
    ApprovalJob,
    ApprovalRequestEvent,
    AssistantDeltaEvent,
    HermesAgentApiClient,
    HermesProtocolError,
    KeepaliveEvent,
    TerminalEvent,
    TerminalOutcome,
    ToolProgressEvent,
    UnreadableApprovalEvent,
    UnreadableApprovalReason,
)
from hermes_agent_api_client.sse import (
    MAX_APPROVAL_EVENT_BYTES,
    MAX_EVENT_DATA_CHARS,
    MAX_PENDING_BYTES,
    async_decode_hermes_sse,
)
from tests.helpers.hermes import partition_bytes, raw_json_object_sse_record

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable

_RUN_ID = "chatcmpl-run-001"
_REQUEST_ID = "request-001"
_GENERATION = 3
_MAX_NAMES = 50
_MAX_NAME_LENGTH = 128
_EVENT_LINE = b"event: approval.request\n"
_ANSWER = b'data: {"choices":[{"delta":{"content":"Done."},"finish_reason":null}]}\n\n'
_FINISH = b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
_REST = b": keepalive\n\n" + _ANSWER + _FINISH
_REST_EVENTS = (
    KeepaliveEvent(),
    AssistantDeltaEvent(text="Done."),
    TerminalEvent(outcome=TerminalOutcome.SUCCESS),
)
_IDENTIFIERS: dict[str, object] = {
    "run_id": _RUN_ID,
    "request_id": _REQUEST_ID,
    "execution_generation": _GENERATION,
}
# C0, DEL, C1, zero-width, text-direction, separator, tag, and blank-glyph characters.
_HIDDEN_TEXT = (
    "a\0b\x1b[31m\r\n\t\x7f\x85"
    "\u200b\u200d\u2060\ufeff\u00ad"
    "\u202a\u202e\u2066\u2069\u200f"
    "\u2028\u2029\U000e0041\u3164  trailing  "
)
_IGNORED: dict[str, object] = {
    "event": "approval.request",
    "timestamp": 1784246400.5,
    "session_id": "ignored",
    "pattern_key": "ignored",
    "pattern_keys": ["ignored"],
    "allow_session": True,
    "allow_permanent": False,
    "smart_denied": True,
    "rule_proposal": {"kind": "ignored", "future": "ignored"},
    "optional": True,
    "created_at": 1784246400.0,
    "deadline_at": 1784246700.0,
    "remaining_s": 299.5,
}


def _minimal(**changes: object) -> dict[str, object]:
    """Build the smallest valid approval request with members added or replaced."""
    return {
        "run_id": _RUN_ID,
        "description": "Unlock the door",
        "choices": ["once", "deny"],
        **changes,
    }


def _effect(**changes: object) -> dict[str, object]:
    """Build one complete effect."""
    return {
        "action": "Send email",
        "recipients": ["one@example.com", "two@example.com"],
        "account": "me@example.com",
        "reversible": False,
        "unreadable": ["bcc"],
        **changes,
    }


def _file_diff(**changes: object) -> dict[str, object]:
    """Build one complete file change."""
    return {
        "path": "/etc/hosts",
        "diff": "@@ -1 +1 @@\n-a\n+b",
        "partial": True,
    } | changes


def _job(**changes: object) -> dict[str, object]:
    """Build one complete scheduled job."""
    return {"index": 1, "name": "Backup", "summary": "Every day at 02:00"} | changes


def _mounts(**changes: object) -> dict[str, object]:
    """Build complete mount facts."""
    return {
        "scope": "listed",
        "source": "configured",
        "paths": ["/workspace", "/root (read-only)"],
        "host_access": True,
        **changes,
    }


def _boundary(**changes: object) -> dict[str, object]:
    """Build one complete boundary."""
    return {
        "host": "tool_host",
        "availability": "verified",
        "mounts": _mounts(),
        "network": {"policy": "off", "source": "configured"},
        **changes,
    }


def _complete() -> dict[str, object]:
    """Build a request that carries every public field."""
    return _minimal(
        request_id=_REQUEST_ID,
        execution_generation=_GENERATION,
        approval_kind="schedule_edit",
        command="rm -rf /tmp/cache",
        why="Recursive delete",
        effect=_effect(),
        file_diff=_file_diff(),
        jobs=[_job(), _job(index=2, name="Report", summary="Weekly")],
        runs_on="docker",
        boundary=_boundary(),
        edit={"job": {"prompt": "caf\u00e9", "days": [1, 2]}, "enabled": True},
        timeout_s=300,
        future="reported",
    )


def _record(document: object) -> bytes:
    """Encode one approval record the way Hermes does."""
    return _EVENT_LINE + b"data: " + json.dumps(document).encode() + b"\n\n"


async def _decode(*chunks: bytes) -> tuple[object, ...]:
    """Decode one bounded stream into its public events."""

    async def source() -> AsyncIterator[bytes]:
        for chunk in chunks:
            yield chunk

    return tuple([event async for event in async_decode_hermes_sse(source())])


async def _decode_first(record: bytes) -> object:
    """Decode one record and require the rest of the turn to arrive after it."""
    first, *rest = await _decode(record + _REST)
    assert tuple(rest) == _REST_EVENTS
    return first


async def _decode_request(document: object) -> ApprovalRequestEvent:
    """Decode one readable approval request."""
    event = await _decode_first(_record(document))
    assert isinstance(event, ApprovalRequestEvent)
    return event


def _sized_record(size: int, *, lines: int = 1) -> bytes:
    """Build a valid request whose whole event occupies exactly this many bytes."""
    opening = _EVENT_LINE + b"data: " + json.dumps(_minimal())[:-1].encode()
    opening += b"\ndata: " * (lines - 1) + b',"command":"'
    closing = b'"}\n\n'
    record = opening + b"x" * (size - len(opening) - len(closing)) + closing
    assert len(record) == size
    return record


async def test_every_field_is_exposed() -> None:
    """One complete frame yields every public field, field by field."""
    event = await _decode_request(_complete())

    assert event.run_id == _RUN_ID
    assert event.request_id == _REQUEST_ID
    assert event.execution_generation == _GENERATION
    assert event.description == "Unlock the door"
    assert event.choices == (ApprovalChoice.ONCE, ApprovalChoice.DENY)
    assert event.kind == "schedule_edit"
    assert event.command == "rm -rf /tmp/cache"
    assert event.why == "Recursive delete"
    assert event.effect == ApprovalEffect(
        action="Send email",
        recipients=("one@example.com", "two@example.com"),
        account="me@example.com",
        reversible=False,
        unreadable=("bcc",),
    )
    assert event.file_diff == ApprovalFileDiff(
        path="/etc/hosts", diff="@@ -1 +1 @@\n-a\n+b", partial=True
    )
    assert event.jobs == (
        ApprovalJob(index=1, name="Backup", summary="Every day at 02:00"),
        ApprovalJob(index=2, name="Report", summary="Weekly"),
    )
    assert event.runs_on == "docker"
    assert event.boundary == ApprovalBoundary(
        host="tool_host",
        availability="verified",
        mounts=ApprovalBoundaryMounts(
            scope="listed",
            source="configured",
            paths=("/workspace", "/root (read-only)"),
            host_access=True,
        ),
        network=ApprovalBoundaryNetwork(policy="off", source="configured"),
    )
    assert event.edit_json == (
        "{\n"
        '  "job": {\n'
        '    "prompt": "caf\u00e9",\n'
        '    "days": [\n'
        "      1,\n"
        "      2\n"
        "    ]\n"
        "  },\n"
        '  "enabled": true\n'
        "}"
    )
    assert event.timeout_s == 300.0  # noqa: PLR2004 - the value sent above
    assert type(event.timeout_s) is float
    assert event.unrecognised_fields == ("future",)
    assert len(ApprovalRequestEvent.model_fields) == len(_complete())


_DEFAULTS: dict[str, object] = {
    "request_id": None,
    "execution_generation": None,
    "kind": "command",
    "command": "",
    "why": None,
    "effect": None,
    "file_diff": None,
    "jobs": (),
    "runs_on": None,
    "boundary": None,
    "edit_json": None,
    "timeout_s": None,
    "unrecognised_fields": (),
}


async def test_minimal_frame_uses_every_default() -> None:
    """Omitted members have one documented value each."""
    event = await _decode_request(_minimal())

    assert {name: getattr(event, name) for name in _DEFAULTS} == _DEFAULTS
    assert set(ApprovalRequestEvent.model_fields) == {
        "run_id",
        "description",
        "choices",
        *_DEFAULTS,
    }


async def test_null_display_members_mean_omitted() -> None:
    """Hermes types these members as nullable, so null carries no content."""
    nulls = dict.fromkeys(
        (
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
    )

    assert await _decode_request(_minimal(**nulls)) == await _decode_request(_minimal())


async def test_optional_nested_members_use_the_hermes_defaults() -> None:
    """Only members with a default in Hermes's contract may be missing."""
    event = await _decode_request(
        _minimal(
            effect={"action": "Send", "recipients": [], "unreadable": []},
            file_diff={"path": "a", "diff": "b"},
            jobs=[{"index": 1}],
            boundary=_boundary(mounts={"scope": "host", "source": "verified"}),
        )
    )

    assert event.effect is not None
    assert event.effect.recipients == event.effect.unreadable == ()
    assert event.effect.account is None
    assert event.effect.reversible is None
    assert event.file_diff is not None
    assert event.file_diff.partial is False
    assert event.jobs == (ApprovalJob(index=1, name="", summary=""),)
    assert event.boundary is not None
    assert event.boundary.mounts.paths == ()
    assert event.boundary.mounts.host_access is None


async def test_null_mount_paths_mean_omitted() -> None:
    """The one nullable array in a nested object reads as empty."""
    event = await _decode_request(
        _minimal(boundary=_boundary(mounts=_mounts(paths=None)))
    )

    assert event.boundary is not None
    assert event.boundary.mounts.paths == ()


async def test_new_hermes_values_do_not_break_a_turn() -> None:
    """Closed upstream vocabularies stay open strings here."""
    event = await _decode_request(
        _minimal(
            approval_kind="future-kind",
            runs_on="",
            boundary={
                "host": "future-host",
                "availability": "future-availability",
                "mounts": {"scope": "future-scope", "source": "future-source"},
                "network": {"policy": "future-policy", "source": ""},
            },
        )
    )

    assert event.kind == "future-kind"
    assert event.runs_on == ""
    assert event.boundary is not None
    assert event.boundary.host == "future-host"
    assert event.boundary.availability == "future-availability"
    assert event.boundary.mounts.scope == "future-scope"
    assert event.boundary.mounts.source == "future-source"
    assert event.boundary.network.policy == "future-policy"
    assert event.boundary.network.source == ""


@pytest.mark.parametrize(
    ("wire", "expected"),
    [
        ("0.5", 0.5),
        ("300", 300.0),
        ("0", None),
        ("-1", None),
        ("-0.0", None),
        ("NaN", None),
        ("Infinity", None),
        ("-Infinity", None),
        ("1e999", None),
        ("1" + "0" * 400, None),
    ],
)
async def test_unusable_timeouts_are_absent(wire: str, expected: object) -> None:
    """A timeout that never ends or has already ended is not a timeout."""
    members = [(name, json.dumps(value)) for name, value in _minimal().items()]
    event = await _decode_first(
        raw_json_object_sse_record(
            (*members, ("timeout_s", wire)), event="approval.request"
        )
    )

    assert isinstance(event, ApprovalRequestEvent)
    assert event.timeout_s == expected


def test_constructed_timeouts_follow_the_wire_rules() -> None:
    """Consumers' test doubles cannot hold a timeout that the wire refuses."""
    for timeout in (math.nan, math.inf, 0.0, -1.0):
        event = ApprovalRequestEvent(
            run_id="run", description="", choices=(), timeout_s=timeout
        )
        assert event.timeout_s is None


async def test_unknown_fields_are_reported_by_dotted_name() -> None:
    """Every field this client does not expose is named, and only once."""
    secret = {"inner": "value"}
    event = await _decode_request(
        _minimal(
            zebra=1,
            alpha=secret,
            effect=_effect(cost="high"),
            file_diff=_file_diff(mode="0777"),
            jobs=[_job(owner="a"), _job(owner="b", repeat=2)],
            boundary=_boundary(
                gpu=True,
                mounts=_mounts(devices=["/dev/sda"], timestamp=1),
                network={"policy": "on", "source": "configured", "allow": []},
            ),
            edit={"anything": {"goes": 1}},
        )
    )

    assert event.unrecognised_fields == (
        "alpha",
        "boundary.gpu",
        "boundary.mounts.devices",
        "boundary.mounts.timestamp",
        "boundary.network.allow",
        "effect.cost",
        "file_diff.mode",
        "jobs.owner",
        "jobs.repeat",
        "zebra",
    )


@pytest.mark.parametrize("name", sorted(_IGNORED))
async def test_each_bookkeeping_field_is_ignored(name: str) -> None:
    """A known field with nothing to show leaves the request unchanged."""
    event = await _decode_request(_minimal(**{name: _IGNORED[name]}))

    assert event == await _decode_request(_minimal())


async def test_bookkeeping_fields_are_ignored_together() -> None:
    """All known fields with nothing to show can arrive in one frame."""
    event = await _decode_request(_minimal(**_IGNORED))

    assert event == await _decode_request(_minimal())


async def test_unrecognised_names_are_bounded_and_cleaned() -> None:
    """A name cannot carry control characters or grow without limit."""
    event = await _decode_request(
        _minimal(
            **{
                "a\0b\x1b\x85\ud800": 1,
                "b\0": 1,
                "b\u0100": 1,
                "n" * (_MAX_NAME_LENGTH + 1): 1,
                "z" * _MAX_NAME_LENGTH: 1,
            }
        )
    )

    assert event.unrecognised_fields == (
        "a\ufffdb\ufffd\ufffd\ufffd",
        "b\u0100",
        "b\ufffd",
        "n" * _MAX_NAME_LENGTH,
        "z" * _MAX_NAME_LENGTH,
    )


@pytest.mark.parametrize("extra", [0, 1, 100])
async def test_unrecognised_names_say_when_there_were_more(extra: int) -> None:
    """Fifty names are kept, and a last entry marks any others."""
    names = [f"field_{index:03}" for index in range(_MAX_NAMES + extra)]
    event = await _decode_request(_minimal(**dict.fromkeys(reversed(names), 1)))

    marker = ("...",) if extra else ()
    assert event.unrecognised_fields == (*names[:_MAX_NAMES], *marker)


async def test_long_names_that_look_alike_are_still_counted() -> None:
    """Names that differ only past the limit are not merged into one."""
    prefix = "n" * _MAX_NAME_LENGTH
    names = [f"{prefix}{index}" for index in range(_MAX_NAMES + 1)]
    event = await _decode_request(_minimal(**dict.fromkeys(names, 1)))

    assert event.unrecognised_fields == (*[prefix] * _MAX_NAMES, "...")


async def test_text_arrives_unaltered() -> None:
    """Control, invisible, and direction characters never reject or change text."""
    event = await _decode_request(
        _minimal(
            description=_HIDDEN_TEXT,
            command=_HIDDEN_TEXT,
            why=_HIDDEN_TEXT,
            runs_on=_HIDDEN_TEXT,
            file_diff=_file_diff(diff=_HIDDEN_TEXT, path=_HIDDEN_TEXT),
            effect=_effect(action=_HIDDEN_TEXT, recipients=[_HIDDEN_TEXT]),
            jobs=[_job(name=_HIDDEN_TEXT, summary=_HIDDEN_TEXT)],
            edit={"text": _HIDDEN_TEXT},
        )
    )

    assert event.description == _HIDDEN_TEXT
    assert event.command == _HIDDEN_TEXT
    assert event.why == _HIDDEN_TEXT
    assert event.runs_on == _HIDDEN_TEXT
    assert event.file_diff is not None
    assert event.file_diff.diff == _HIDDEN_TEXT
    assert event.file_diff.path == _HIDDEN_TEXT
    assert event.effect is not None
    assert event.effect.action == _HIDDEN_TEXT
    assert event.effect.recipients == (_HIDDEN_TEXT,)
    assert event.jobs[0].name == event.jobs[0].summary == _HIDDEN_TEXT
    assert event.edit_json is not None
    assert json.loads(event.edit_json) == {"text": _HIDDEN_TEXT}


@pytest.mark.parametrize("character", ['"', "\\", "\0", "\u202e", "\U0001f512"])
async def test_largest_hermes_diff_fits_after_escaping(character: str) -> None:
    """A full-length diff arrives even when every character is escaped."""
    diff = character * 40_000
    record = _record(_minimal(file_diff=_file_diff(diff=diff)))
    assert len(record) > MAX_EVENT_DATA_CHARS

    event = await _decode_first(record)

    assert isinstance(event, ApprovalRequestEvent)
    assert event.file_diff is not None
    assert event.file_diff.diff == diff


def _without(document: dict[str, object], name: str) -> dict[str, object]:
    """Copy one object without one member."""
    return {key: value for key, value in document.items() if key != name}


_NO_ITEMS: list[object] = []
_NO_MEMBERS: dict[str, object] = {}
_MALFORMED_MEMBERS: tuple[dict[str, object], ...] = (
    *({"approval_kind": value} for value in (1, ["command"])),
    *({"command": value} for value in (1, {"a": 1})),
    {"why": False},
    {"runs_on": ["docker"]},
    *({"timeout_s": value} for value in ("300", True, [300])),
    *({"edit": value} for value in ("text", 1, _NO_ITEMS, [_NO_MEMBERS])),
    *({"effect": value} for value in ("text", _NO_ITEMS, [_effect()], _NO_MEMBERS)),
    *(
        {"effect": _without(_effect(), name)}
        for name in ("action", "recipients", "unreadable")
    ),
    *({"effect": _effect(action=value)} for value in (None, 1)),
    *({"effect": _effect(recipients=value)} for value in (None, "a", [1], _NO_MEMBERS)),
    {"effect": _effect(account=1)},
    *({"effect": _effect(reversible=value)} for value in (0, "no")),
    *({"effect": _effect(unreadable=value)} for value in (None, [None])),
    *({"file_diff": value} for value in ("text", _NO_ITEMS, _NO_MEMBERS)),
    *({"file_diff": _without(_file_diff(), name)} for name in ("path", "diff")),
    *({"file_diff": _file_diff(path=value)} for value in (None, ["a"])),
    *({"file_diff": _file_diff(diff=value)} for value in (None, ["a"])),
    *({"file_diff": _file_diff(partial=value)} for value in (None, 1, "true")),
    *(
        {"jobs": value}
        for value in ("text", _job(), [None], ["a"], [_NO_ITEMS], [_NO_MEMBERS])
    ),
    *({"jobs": [_job(), _job(index=value)]} for value in (None, "1", 1.0, True)),
    {"jobs": [_job(name=None)]},
    {"jobs": [_job(summary=1)]},
    *({"boundary": value} for value in ("text", _NO_ITEMS, _NO_MEMBERS)),
    *(
        {"boundary": _without(_boundary(), name)}
        for name in ("host", "availability", "mounts", "network")
    ),
    {"boundary": _boundary(host=1)},
    {"boundary": _boundary(availability=None)},
    *(
        {"boundary": _boundary(mounts=value)}
        for value in (None, _NO_ITEMS, "host", _NO_MEMBERS)
    ),
    *(
        {"boundary": _boundary(mounts=_without(_mounts(), name))}
        for name in ("scope", "source")
    ),
    *(
        {"boundary": _boundary(mounts=_mounts(paths=value))}
        for value in ("/", [1], {"/": 1})
    ),
    {"boundary": _boundary(mounts=_mounts(host_access="yes"))},
    *(
        {"boundary": _boundary(network=value)}
        for value in (None, _NO_ITEMS, _NO_MEMBERS)
    ),
    {"boundary": _boundary(network={"policy": "on"})},
    {"boundary": _boundary(network={"policy": 1, "source": "configured"})},
)


@pytest.mark.parametrize("changes", _MALFORMED_MEMBERS)
@pytest.mark.parametrize("identifiers", [_IDENTIFIERS, {}], ids=["known", "unknown"])
async def test_malformed_members_are_unreadable(
    changes: dict[str, object],
    identifiers: dict[str, object],
) -> None:
    """A malformed request is reported with the identifiers that can deny it."""
    document = _without(_minimal(**changes), "run_id") | identifiers

    event = await _decode_first(_record(document))

    assert event == UnreadableApprovalEvent.model_validate(
        {"reason": UnreadableApprovalReason.MALFORMED, **identifiers}
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("run_id", "a/../b"),
        ("run_id", None),
        ("request_id", "a?x=1"),
        ("request_id", None),
        ("request_id", 7),
        ("execution_generation", -1),
        ("execution_generation", True),
        ("execution_generation", None),
        ("execution_generation", 1.0),
    ],
)
async def test_only_valid_identifiers_are_reported(name: str, value: object) -> None:
    """One unsafe identifier is withheld without losing the others."""
    event = await _decode_first(_record(_minimal(**(_IDENTIFIERS | {name: value}))))

    assert event == UnreadableApprovalEvent.model_validate(
        {
            "reason": UnreadableApprovalReason.MALFORMED,
            **_without(_IDENTIFIERS, name),
        }
    )


@pytest.mark.parametrize("name", sorted(_IDENTIFIERS))
async def test_repeated_identifiers_are_withheld(name: str) -> None:
    """An identifier with two values cannot address one request."""
    members = [
        (key, json.dumps(value)) for key, value in _minimal(**_IDENTIFIERS).items()
    ]
    members.append((name, json.dumps(_IDENTIFIERS[name])))

    event = await _decode_first(
        raw_json_object_sse_record(tuple(members), event="approval.request")
    )

    assert event == UnreadableApprovalEvent.model_validate(
        {
            "reason": UnreadableApprovalReason.MALFORMED,
            **_without(_IDENTIFIERS, name),
        }
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("command", '"a"'),
        ("effect", '{"action":"a","recipients":[],"unreadable":[],"action":"b"}'),
        ("boundary", '{"mounts":{"scope":"a","scope":"b"}}'),
        ("edit", '{"a":{"b":1,"b":2}}'),
    ],
)
async def test_repeated_display_members_are_unreadable(name: str, value: str) -> None:
    """A member with two values would show only one of them."""
    members = [(key, json.dumps(item)) for key, item in _minimal().items()]
    members += [("command", '"b"'), (name, value)]

    event = await _decode_first(
        raw_json_object_sse_record(tuple(members), event="approval.request")
    )

    assert event == UnreadableApprovalEvent(
        reason=UnreadableApprovalReason.MALFORMED, run_id=_RUN_ID
    )


async def test_repeated_fields_without_display_content_are_harmless() -> None:
    """Repeated ignored and unknown fields hide nothing that is shown."""
    members = [(key, json.dumps(item)) for key, item in _minimal().items()]
    members += [("timestamp", "1"), ("timestamp", "2"), ("new", "1"), ("new", "2")]

    event = await _decode_first(
        raw_json_object_sse_record(tuple(members), event="approval.request")
    )

    assert isinstance(event, ApprovalRequestEvent)
    assert event.unrecognised_fields == ("new",)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{not-json}",
        b"[]",
        b"null",
        b'"text"',
        b"[" * 200_000,
        b'{"run_id":"run-1"',
    ],
)
async def test_undecodable_requests_have_no_identifiers(data: bytes) -> None:
    """A request that is not a JSON object is still reported."""
    event = await _decode_first(_EVENT_LINE + b"data: " + data + b"\n\n")

    assert event == UnreadableApprovalEvent(reason=UnreadableApprovalReason.MALFORMED)


@pytest.mark.parametrize("depth", [5_000, 50_000])
@pytest.mark.parametrize("name", ["edit", "description", "jobs"])
async def test_extreme_nesting_is_unreadable(name: str, depth: int) -> None:
    """Nesting deeper than Python can walk never escapes as another failure."""
    members = [(key, json.dumps(item)) for key, item in _minimal().items()]
    nested = '{"a":' + "[" * depth + "]" * depth + "}"
    record = raw_json_object_sse_record(
        (*(pair for pair in members if pair[0] != name), (name, nested)),
        event="approval.request",
    )

    event = await _decode_first(record)

    assert isinstance(event, UnreadableApprovalEvent)
    assert event.reason is UnreadableApprovalReason.MALFORMED


async def test_indentation_cannot_multiply_an_edit_without_limit() -> None:
    """A small frame cannot expand into an enormous indented text."""
    depth = 150
    nested = "[" * depth + ",".join("1" * 200_000) + "]" * depth
    members = [(key, json.dumps(item)) for key, item in _minimal().items()]

    event = await _decode_first(
        raw_json_object_sse_record(
            (*members, ("edit", f'{{"a":{nested}}}')), event="approval.request"
        )
    )

    assert event == UnreadableApprovalEvent(
        reason=UnreadableApprovalReason.MALFORMED, run_id=_RUN_ID
    )


@pytest.mark.parametrize("bytewise", [False, True], ids=["whole", "bytewise"])
@pytest.mark.parametrize(
    "data",
    [b'{"run_id":"run\xff"}', b'{"run_id":"run-1","command":"\xf0\x9f'],
    ids=["invalid", "truncated"],
)
async def test_invalid_encoding_is_an_unreadable_request(
    data: bytes,
    bytewise: object,
) -> None:
    """Bytes that are not UTF-8 spoil the request and not the turn."""
    payload = _EVENT_LINE + b"data: " + data + b"\ndata: more\n\n" + _REST
    chunks = partition_bytes(payload) if bytewise else (payload,)

    assert await _decode(*chunks) == (
        UnreadableApprovalEvent(reason=UnreadableApprovalReason.MALFORMED),
        *_REST_EVENTS,
    )


def test_approval_limit_is_one_mebibyte() -> None:
    """The larger limit is the agreed number of bytes."""
    assert MAX_APPROVAL_EVENT_BYTES == 1_048_576  # noqa: PLR2004 - the contract


@pytest.mark.parametrize("lines", [1, 2], ids=["one-line", "several-lines"])
@pytest.mark.parametrize("chunk_size", [4_093, 2_000_000])
async def test_request_at_the_limit_is_read(lines: int, chunk_size: int) -> None:
    """A whole event of exactly the limit arrives with the rest of its turn."""
    payload = _sized_record(MAX_APPROVAL_EVENT_BYTES, lines=lines) + _REST

    event, *rest = await _decode(*_chunks(payload, chunk_size))

    assert isinstance(event, ApprovalRequestEvent)
    assert set(event.command) == {"x"}
    assert tuple(rest) == _REST_EVENTS


def _chunks(payload: bytes, size: int) -> Iterable[bytes]:
    """Split a payload into transport chunks of one size."""
    return (payload[start : start + size] for start in range(0, len(payload), size))


@pytest.mark.parametrize("excess", [1, 2, 3, 2_000_000])
@pytest.mark.parametrize("lines", [1, 2], ids=["one-line", "several-lines"])
@pytest.mark.parametrize("chunk_size", [65_536, 4_000_000])
async def test_request_over_the_limit_is_reported_and_skipped(
    excess: int,
    lines: int,
    chunk_size: int,
) -> None:
    """One byte too many discards only that event."""
    payload = _sized_record(MAX_APPROVAL_EVENT_BYTES + excess, lines=lines) + _REST

    assert await _decode(*_chunks(payload, chunk_size)) == (
        UnreadableApprovalEvent(reason=UnreadableApprovalReason.TOO_LARGE),
        *_REST_EVENTS,
    )


@pytest.mark.parametrize("newline", [b"\n", b"\r", b"\r\n"])
async def test_discarding_follows_every_line_ending(newline: bytes) -> None:
    """Many short lines after the limit are skipped up to the blank line."""
    filler = (b"data: " + b"x" * 1_000 + b"\n") * 2_000
    payload = (_EVENT_LINE + filler + b"event: other\n\n" + _REST).replace(
        b"\n", newline
    )

    assert await _decode(*_chunks(payload, 65_536)) == (
        UnreadableApprovalEvent(reason=UnreadableApprovalReason.TOO_LARGE),
        *_REST_EVENTS,
    )


@pytest.mark.parametrize("newline", [b"\n", b"\r", b"\r\n"])
@pytest.mark.parametrize(
    "large",
    [
        _sized_record(MAX_APPROVAL_EVENT_BYTES - 8),
        _sized_record(MAX_APPROVAL_EVENT_BYTES + 1),
    ],
    ids=["readable", "too-large"],
)
async def test_each_event_starts_afresh(newline: bytes, large: bytes) -> None:
    """A large request leaves no limit or size behind for the next event."""
    progress = (
        b"event: hermes.tool.progress\n"
        b'data: {"toolCallId":"call","tool":"lock","status":"running"}\n\n'
    )
    # CRLF adds one byte for each of the first two lines and the blank line's CR.
    allowance = 2 if newline == b"\r\n" else 0
    exact = _sized_record(MAX_APPROVAL_EVENT_BYTES - allowance)
    payload = (large + progress + exact + _ANSWER + exact).replace(b"\n", newline)
    oversized_answer = _ANSWER.replace(b"Done.", b"x" * MAX_EVENT_DATA_CHARS)
    events: list[type] = []

    async def source() -> AsyncIterator[bytes]:
        yield payload
        yield oversized_answer

    async def read() -> None:
        async for event in async_decode_hermes_sse(source()):
            events.append(type(event))  # noqa: PERF401 - keeps what came first

    with pytest.raises(HermesProtocolError):
        await read()

    first = ApprovalRequestEvent
    if len(large) > MAX_APPROVAL_EVENT_BYTES:
        first = UnreadableApprovalEvent
    assert events == [
        first,
        ToolProgressEvent,
        ApprovalRequestEvent,
        AssistantDeltaEvent,
        ApprovalRequestEvent,
    ]


async def test_repeating_the_event_name_keeps_the_larger_limit() -> None:
    """The same name after the data changes nothing."""
    record = _sized_record(200_000)
    payload = record[:-1] + _EVENT_LINE + b"\n"

    assert isinstance(await _decode_first(payload), ApprovalRequestEvent)


async def test_invalid_encoding_after_a_late_name_is_unreadable() -> None:
    """The event name decides, even when it did not raise the limit."""
    event = await _decode_first(b"data: {\n" + _EVENT_LINE + b"data: \xff\n\n")

    assert event == UnreadableApprovalEvent(reason=UnreadableApprovalReason.MALFORMED)


async def test_every_line_ending_byte_counts() -> None:
    """CRLF endings inside an event use up its limit."""
    record = _sized_record(MAX_APPROVAL_EVENT_BYTES)
    payload = record.replace(b"\n", b"\r\n")

    assert await _decode_first(payload) == UnreadableApprovalEvent(
        reason=UnreadableApprovalReason.TOO_LARGE
    )


@pytest.mark.parametrize(
    "chunk",
    [b"x" * 65_536, (b"data: " + b"x" * 1_017 + b"\n") * 64],
    ids=["one-line", "several-lines"],
)
async def test_discarding_keeps_no_data(chunk: bytes) -> None:
    """Memory stops growing once an event has passed its limit."""
    held: list[int] = []

    async def source() -> AsyncIterator[bytes]:
        yield _EVENT_LINE + b"data: "
        for sent in range(0, 4 * MAX_APPROVAL_EVENT_BYTES, len(chunk)):
            yield chunk
            if sent > MAX_APPROVAL_EVENT_BYTES:
                held.append(tracemalloc.get_traced_memory()[0])
        yield b"\n\n\n" + _REST

    tracemalloc.start()
    try:
        events = tuple([event async for event in async_decode_hermes_sse(source())])
    finally:
        tracemalloc.stop()

    assert events == (
        UnreadableApprovalEvent(reason=UnreadableApprovalReason.TOO_LARGE),
        *_REST_EVENTS,
    )
    assert max(held) < 2 * len(chunk)


async def test_stream_ending_inside_a_discarded_event_fails() -> None:
    """A turn cut off in a large request has no honest ending."""
    with pytest.raises(HermesProtocolError):
        await _decode(_EVENT_LINE + b"data: " + b"x" * 2_000_000)


@pytest.mark.parametrize("name", [b"message", b"hermes.tool.progress", b"future"])
@pytest.mark.parametrize("size", [MAX_EVENT_DATA_CHARS + 1, MAX_PENDING_BYTES + 1])
async def test_other_events_keep_their_limits(name: bytes, size: int) -> None:
    """Only approval requests have room for more data."""
    record = b"event: " + name + b"\ndata: " + b"x" * size + b"\n\n"

    with pytest.raises(HermesProtocolError):
        await _decode(record + _REST)


@pytest.mark.parametrize("size", [MAX_EVENT_DATA_CHARS, MAX_EVENT_DATA_CHARS + 1])
async def test_late_event_name_has_the_ordinary_limit(size: int) -> None:
    """A name after the data cannot raise the limit that applied to it."""
    opening = json.dumps(_minimal())[:-1] + ', "command": "'
    data = opening + "x" * (size - len(opening) - 2) + '"}'
    payload = b"data: " + data.encode() + b"\n" + _EVENT_LINE + b"\n"

    if size > MAX_EVENT_DATA_CHARS:
        with pytest.raises(HermesProtocolError):
            await _decode(payload + _REST)
    else:
        assert isinstance(await _decode_first(payload), ApprovalRequestEvent)


async def test_late_event_name_limits_later_data_too() -> None:
    """More data after a late name still counts against the ordinary limit."""
    payload = b"data: {\n" + _EVENT_LINE + b"data: " + b"x" * MAX_EVENT_DATA_CHARS

    with pytest.raises(HermesProtocolError):
        await _decode(payload + b"\n\n" + _REST)


@pytest.mark.parametrize(
    "large_line",
    [
        b"data: " + b"x" * MAX_EVENT_DATA_CHARS + b"x\n",
        b": " + b"x" * MAX_PENDING_BYTES + b"\n",
    ],
    ids=["data", "line"],
)
async def test_changing_the_name_restores_the_ordinary_limits(
    large_line: bytes,
) -> None:
    """Another event cannot borrow the larger limit by renaming itself."""
    with pytest.raises(HermesProtocolError):
        await _decode(_EVENT_LINE + large_line + b"event: future\n\n" + _REST)


async def test_the_last_event_name_decides_the_event() -> None:
    """Renaming within the ordinary limits behaves as it did before."""
    renamed = _EVENT_LINE + b"data: {}\nevent: future\n\n"

    assert await _decode(renamed + _REST) == _REST_EVENTS


@pytest.mark.parametrize(
    "record",
    [
        _record(_minimal()),
        _record({}),
        _EVENT_LINE + b"data: " + b"x" * 1_100_000 + b"\n\n",
    ],
    ids=["readable", "malformed", "too-large"],
)
async def test_requests_after_the_terminal_event_still_fail(record: bytes) -> None:
    """A finished turn cannot ask for an approval."""
    finish = _FINISH.partition(b"data: [DONE]")[0]

    with pytest.raises(HermesProtocolError):
        await _decode(finish + record + b"data: [DONE]\n\n")


async def test_done_marker_stays_reserved() -> None:
    """The end marker under an approval name is still a broken stream."""
    with pytest.raises(HermesProtocolError):
        await _decode(_EVENT_LINE + b"data: [DONE]\n\n")


async def test_answering_works_unchanged_with_every_field() -> None:
    """A complete request is answered with the same three facts as before."""
    answers: list[tuple[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(200, content=_record(_complete()) + _REST)
        answers.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200)

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http_client,
        HermesAgentApiClient(
            "https://hermes.example", "bearer", http_client=http_client
        ) as client,
    ):
        async for event in client.stream_chat_events({"messages": []}):
            if isinstance(event, ApprovalRequestEvent):
                await client.respond_to_approval(
                    event.run_id,
                    ApprovalChoice.ONCE,
                    request_id=event.request_id,
                    execution_generation=event.execution_generation,
                )

    assert answers == [
        (
            f"/v1/runs/{_RUN_ID}/approval",
            {
                "choice": "once",
                "request_id": _REQUEST_ID,
                "execution_generation": _GENERATION,
            },
        )
    ]


async def test_unreadable_request_can_be_denied_and_the_turn_finished() -> None:
    """The reported identifiers are enough to refuse the request."""
    answers: list[object] = []
    document = _complete() | {"effect": "malformed"}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(200, content=_record(document) + _REST)
        answers.append(json.loads(request.content))
        return httpx.Response(200)

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http_client,
        HermesAgentApiClient(
            "https://hermes.example", "bearer", http_client=http_client
        ) as client,
    ):
        events: list[object] = []
        async for event in client.stream_chat_events({"messages": []}):
            events.append(event)
            if isinstance(event, UnreadableApprovalEvent):
                assert event.run_id is not None
                await client.respond_to_approval(
                    event.run_id,
                    ApprovalChoice.DENY,
                    request_id=event.request_id,
                    execution_generation=event.execution_generation,
                )

    assert answers == [{"choice": "deny", **_without(_IDENTIFIERS, "run_id")}]
    assert tuple(events[1:]) == _REST_EVENTS


_PRIVATE_NUMBER = 918_273_645


def _private_request() -> dict[str, object]:
    """Build a complete request with a marker in every private position."""
    return {
        "run_id": "private-run",
        "request_id": "private-request",
        "execution_generation": _PRIVATE_NUMBER,
        "description": "private-description",
        "choices": ["once"],
        "approval_kind": "private-kind",
        "command": "private-command",
        "why": "private-why",
        "effect": _effect(
            action="private-action",
            recipients=["private-recipient"],
            account="private-account",
            unreadable=["private-unreadable"],
        ),
        "file_diff": _file_diff(path="private-path", diff="private-diff"),
        "jobs": [_job(name="private-name", summary="private-summary")],
        "runs_on": "private-machine",
        "boundary": {
            "host": "private-host",
            "availability": "private-availability",
            "mounts": {
                "scope": "private-scope",
                "source": "private-source",
                "paths": ["private-mount"],
            },
            "network": {"policy": "private-policy", "source": "private-source"},
        },
        "edit": {"private-key": "private-value"},
        "private-unknown": "private-value",
    }


def _models(value: object) -> list[BaseModel]:
    """List one model and every model nested inside it."""
    if isinstance(value, tuple):
        items = cast("tuple[object, ...]", value)
        return [model for item in items for model in _models(item)]
    if not isinstance(value, BaseModel):
        return []
    return [value, *(model for _, item in value for model in _models(item))]


def _assert_private(text: str) -> None:
    """Require that no marker survived in one rendered text."""
    assert "private" not in text
    assert str(_PRIVATE_NUMBER) not in text


async def test_text_forms_hide_every_private_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No text form of an event or a nested model repeats what it holds."""
    event = await _decode_request(_private_request())
    unreadable = await _decode_first(
        _record(_private_request() | {"effect": "private-effect"})
    )
    assert isinstance(unreadable, UnreadableApprovalEvent)
    assert unreadable.run_id == "private-run"
    models = [*_models(event), *_models(unreadable)]
    assert {type(model) for model in models} == {
        ApprovalRequestEvent,
        ApprovalEffect,
        ApprovalFileDiff,
        ApprovalJob,
        ApprovalBoundary,
        ApprovalBoundaryMounts,
        ApprovalBoundaryNetwork,
        UnreadableApprovalEvent,
    }

    with caplog.at_level(logging.DEBUG):
        for model in models:
            logging.getLogger("consumer").debug("%s %r", model, model)
            for text in (repr(model), str(model), f"{model}", repr([model])):
                _assert_private(text)

    assert caplog.records
    _assert_private(caplog.text)


async def test_validation_errors_hide_rejected_values() -> None:
    """Constructing a model wrongly does not repeat its input."""
    event = await _decode_request(_private_request())
    unreadable = UnreadableApprovalEvent(
        reason=UnreadableApprovalReason.MALFORMED, run_id="private-run"
    )

    for model in (*_models(event), *_models(unreadable)):
        for name in type(model).model_fields:
            changes = dict(model) | {name: {"private-wrong": "private-wrong"}}
            with pytest.raises(ValidationError) as caught:
                type(model).model_validate(changes)
            _assert_private(str(caught.value))
            _assert_private(repr(caught.value))


async def test_refused_assignments_hide_the_new_value() -> None:
    """Trying to change a frozen model does not repeat the value."""
    event = await _decode_request(_private_request())
    unreadable = UnreadableApprovalEvent(reason=UnreadableApprovalReason.TOO_LARGE)

    for model in (*_models(event), *_models(unreadable)):
        for name in (*type(model).model_fields, "unplanned"):
            before = repr(dict(model))
            with pytest.raises(ValidationError, match="Instance is frozen") as caught:
                setattr(model, name, "private-wrong")
            _assert_private(str(caught.value))
            _assert_private(repr(caught.value))
            assert repr(dict(model)) == before


async def test_later_failures_hide_an_earlier_request() -> None:
    """A stream that breaks after a request does not repeat the request."""
    stream = _record(_private_request()) + b"data: {private-broken}\n\n"

    with pytest.raises(HermesProtocolError) as caught:
        await _decode(stream)

    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None
    cursor = caught.value.__traceback__
    while cursor is not None:
        if (
            cursor.tb_frame.f_globals.get("__name__")
            == async_decode_hermes_sse.__module__
        ):
            _assert_private(repr(cursor.tb_frame.f_locals))
        cursor = cursor.tb_next
    _assert_private(str(caught.value))


def test_public_models_are_frozen_and_strict() -> None:
    """Every new model refuses changes and coercion."""
    job = ApprovalJob(index=1, name="a", summary="b")

    with pytest.raises(ValidationError):
        job.name = "other"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        ApprovalJob.model_validate({"index": "1"})
    with pytest.raises(ValidationError):
        ApprovalEffect.model_validate(
            {"action": "a", "recipients": ["b"], "unreadable": ()}
        )
    with pytest.raises(ValidationError):
        UnreadableApprovalEvent.model_validate({"reason": "malformed"})
    with pytest.raises(ValidationError):
        UnreadableApprovalEvent(
            reason=UnreadableApprovalReason.MALFORMED, run_id="a/../b"
        )
