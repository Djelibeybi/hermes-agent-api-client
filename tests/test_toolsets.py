"""Bounded toolset discovery contract tests."""

from __future__ import annotations

import asyncio
import json
import traceback
from typing import TYPE_CHECKING, cast
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError

from hermes_agent_api_client import (
    HermesAgentApiClient,
    HermesAuthenticationError,
    HermesContractError,
    HermesHttpStatusError,
    HermesProtocolError,
    HermesToolset,
    HermesToolsets,
    HermesTransportError,
)
from tests.helpers.hermes import load_golden_bytes, load_golden_json

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

_BASE_URL = "https://hermes.example/p/beta"
_BEARER = "toolsets-bearer-canary"
_BODY_CANARY = "toolsets-body-canary"
_MAX_TOOLSETS_BYTES = 262_144
_PROBE_DEADLINE_SECONDS = 10.0
_FIXTURE = "toolsets/supported.json"


class _Body(httpx.AsyncByteStream):
    """Yield controlled response bytes and record response closure."""

    def __init__(self, *chunks: bytes, delay: float = 0) -> None:
        self.chunks = chunks
        self.delay = delay
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk after the configured delay."""
        for chunk in self.chunks:
            await asyncio.sleep(self.delay)
            yield chunk

    async def aclose(self) -> None:
        """Record response cleanup."""
        self.closed = True


async def _probe(
    respond: Callable[[httpx.Request], httpx.Response],
) -> HermesToolsets:
    """Run one public probe against a controlled transport."""
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http_client,
        HermesAgentApiClient(_BASE_URL, _BEARER, http_client=http_client) as client,
    ):
        return await client.probe_toolsets()


async def _probe_body(body: bytes) -> HermesToolsets:
    """Probe a successful response carrying the given exact body."""
    return await _probe(
        lambda request: httpx.Response(200, request=request, stream=_Body(body))
    )


def _row(**changes: object) -> dict[str, object]:
    """Build one valid toolset row with selected members replaced."""
    row: dict[str, object] = {
        "name": "web",
        "label": "Web",
        "description": "Search",
        "enabled": True,
        "configured": True,
        "tools": ["web_search"],
    }
    row.update(changes)
    return row


def _without(row: dict[str, object], name: str) -> dict[str, object]:
    """Drop one member from a row."""
    return {key: value for key, value in row.items() if key != name}


def _document(*rows: object, **changes: object) -> bytes:
    """Encode one toolset listing with selected envelope members replaced."""
    document: dict[str, object] = {
        "object": "list",
        "platform": "api_server",
        "data": list(rows),
    }
    document.update(changes)
    return json.dumps(document).encode()


def _assert_secret_free(error: HermesContractError) -> None:
    """Reject secrets and raw bodies from the text and retained traceback."""
    assert error.__cause__ is None
    assert error.__context__ is None
    rendered = [*traceback.format_exception(error), repr(error)]
    cursor = error.__traceback__
    while cursor is not None:
        module = str(cursor.tb_frame.f_globals.get("__name__"))
        if module.startswith("hermes_agent_api_client"):
            rendered.append(repr(cursor.tb_frame.f_locals))
        cursor = cursor.tb_next
    text = "".join(rendered)
    for canary in (_BEARER, _BODY_CANARY, "hermes.example"):
        assert canary not in text


async def test_probe_projects_the_source_derived_listing() -> None:
    """Only the four approved facts survive, in the server's order."""
    result = await _probe_body(load_golden_bytes(_FIXTURE))

    assert result == HermesToolsets(
        toolsets=(
            HermesToolset(
                name="web",
                enabled=True,
                configured=False,
                tools=("web_extract", "web_search"),
            ),
            HermesToolset(
                name="file",
                enabled=True,
                configured=True,
                tools=("patch", "read_file", "search_files", "write_file"),
            ),
            HermesToolset(
                name="x_search",
                enabled=False,
                configured=False,
                tools=("x_search",),
            ),
            HermesToolset(name="stt", enabled=False, configured=True, tools=()),
        )
    )


async def test_probe_never_retains_display_text() -> None:
    """Labels, descriptions and envelope members have no public home."""
    document = load_golden_json(_FIXTURE)
    result = await _probe_body(load_golden_bytes(_FIXTURE))

    assert set(HermesToolsets.model_fields) == {"toolsets"}
    assert set(HermesToolset.model_fields) == {
        "name",
        "enabled",
        "configured",
        "tools",
    }
    rendered = repr(result)
    for row in cast("list[dict[str, str]]", document["data"]):
        assert row["label"] not in rendered
        assert row["description"] not in rendered
    assert "api_server" not in rendered


async def test_probe_uses_the_authenticated_endpoint_without_redirects() -> None:
    """The probe is one bounded authenticated GET below the base path."""
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, request=request, content=_document())

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http_client:
        with patch.object(http_client, "send", wraps=http_client.send) as send:
            async with HermesAgentApiClient(
                _BASE_URL, _BEARER, http_client=http_client
            ) as client:
                assert await client.probe_toolsets() == HermesToolsets(toolsets=())
        assert not http_client.is_closed

    (request,) = requests
    assert request.method == "GET"
    assert str(request.url) == f"{_BASE_URL}/v1/toolsets"
    assert request.headers["Authorization"] == f"Bearer {_BEARER}"
    assert set(request.extensions["timeout"].values()) == {_PROBE_DEADLINE_SECONDS}
    assert send.await_args is not None
    assert send.await_args.kwargs["follow_redirects"] is False


async def test_probe_keeps_duplicate_toolset_names() -> None:
    """The consumer detects duplicates, so the client must not hide them."""
    result = await _probe_body(_document(_row(), _row(enabled=False)))

    assert [(item.name, item.enabled) for item in result.toolsets] == [
        ("web", True),
        ("web", False),
    ]


async def test_probe_ignores_additive_members() -> None:
    """Future members do not break discovery, even when repeated."""
    row = json.dumps(_row(future={"nested": [1]}))[:-1] + ', "future": 2}'
    body = (
        '{"object": "list", "platform": "api_server", "next": null, '
        f'"next": 1, "data": [{row}]}}'
    ).encode()

    assert (await _probe_body(body)).toolsets[0].name == "web"


@pytest.mark.parametrize(
    "name",
    ["a", "x" * 64, "mcp__server__tool-1", "caf\N{LATIN SMALL LETTER E WITH ACUTE}"],
)
async def test_probe_accepts_bounded_names(name: str) -> None:
    """Names up to 64 characters are preserved exactly."""
    (toolset,) = (await _probe_body(_document(_row(name=name, tools=[name])))).toolsets

    assert toolset.name == name
    assert toolset.tools == (name,)


_INVALID_NAMES: tuple[object, ...] = (
    "",
    "x" * 65,
    "has space",
    "has\ttab",
    "line\nbreak",
    "no\N{NO-BREAK SPACE}break",
    "nul\0",
    "del\x7f",
    "c1\x85",
    "c1\x9f",
    "\ud800",
    7,
    None,
)


@pytest.mark.parametrize("name", _INVALID_NAMES)
@pytest.mark.parametrize("member", ["name", "tools"])
async def test_probe_rejects_unsafe_names(member: str, name: object) -> None:
    """A name outside the bound fails the probe rather than being altered."""
    row = _row(**{member: name if member == "name" else ["ok", name]})

    with pytest.raises(HermesProtocolError):
        await _probe_body(_document(row))


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"{",
        b"\xff",
        b"[]",
        b"null",
        b'{"data": ' + b"[" * 100_000,
        b'{"object": "list", "platform": "api_server"}',
        _document(object="hermes.toolsets"),
        _document(platform="cli"),
        _document(data=None),
        _document(data={}),
        _document([]),
        _document("web"),
        *(
            _document(_without(_row(), name))
            for name in ("name", "enabled", "configured", "tools")
        ),
        _document(_row(enabled=1)),
        _document(_row(enabled="true")),
        _document(_row(configured=None)),
        _document(_row(tools="web_search")),
        _document(_row(tools=None)),
        _document(_row(tools={"web_search": True})),
        b'{"object": "list", "platform": "api_server", "data": [], "data": []}',
        _document(_row()).replace(b'"enabled": true', b'"enabled": true, "enabled": 0'),
    ],
)
async def test_probe_rejects_malformed_listings(body: bytes) -> None:
    """Malformed and ambiguous documents fail closed."""
    with pytest.raises(HermesProtocolError) as caught:
        await _probe_body(body)

    assert type(caught.value) is HermesProtocolError
    assert caught.value.retryable is False


async def test_probe_failure_retains_no_response_text() -> None:
    """A rejected document leaves nothing behind in the exception."""
    with pytest.raises(HermesProtocolError) as caught:
        await _probe_body(_document(_row(name=f"{_BODY_CANARY} spaced")))

    _assert_secret_free(caught.value)


@pytest.mark.parametrize("declared", [True, False])
async def test_probe_enforces_its_own_body_limit(declared: object) -> None:
    """The listing may use 256 KiB exactly, and not one byte more."""
    base = _document(_row(description=""))
    exact = _document(_row(description="x" * (_MAX_TOOLSETS_BYTES - len(base))))
    assert len(exact) == _MAX_TOOLSETS_BYTES

    def respond_with(body: bytes) -> Callable[[httpx.Request], httpx.Response]:
        headers = {"content-length": str(len(body))} if declared else {}
        return lambda request: httpx.Response(
            200, request=request, headers=headers, stream=_Body(body[:-1], body[-1:])
        )

    assert (await _probe(respond_with(exact))).toolsets[0].name == "web"
    with pytest.raises(HermesProtocolError):
        await _probe(respond_with(exact + b" "))


@pytest.mark.parametrize(
    ("status_code", "error_type", "retryable"),
    [
        (401, HermesAuthenticationError, False),
        (403, HermesAuthenticationError, False),
        (404, HermesHttpStatusError, False),
        (405, HermesHttpStatusError, False),
        (500, HermesHttpStatusError, True),
    ],
)
async def test_probe_classifies_status_safely(
    status_code: int,
    error_type: type[HermesContractError],
    retryable: object,
) -> None:
    """An older server's 404 or 405 is distinguishable and not retryable."""
    body = _Body(_BODY_CANARY.encode())

    with pytest.raises(error_type) as caught:
        await _probe(
            lambda request: httpx.Response(status_code, request=request, stream=body)
        )

    assert caught.value.status_code == status_code
    assert caught.value.retryable is retryable
    assert body.closed
    _assert_secret_free(caught.value)


async def test_probe_reports_transport_failures_safely() -> None:
    """A connection failure is a retryable transport error."""

    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(_BODY_CANARY, request=request)

    with pytest.raises(HermesTransportError) as caught:
        await _probe(fail)

    assert caught.value.retryable is True
    _assert_secret_free(caught.value)


async def test_probe_has_a_total_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    """A trickling body cannot outlast the shared probe deadline."""
    monkeypatch.setattr(
        "hermes_agent_api_client.client._CAPABILITIES_DEADLINE_SECONDS", 0.01
    )
    body = _Body(*(bytes((value,)) for value in _document()), delay=0.005)

    with pytest.raises(HermesTransportError) as caught:
        await _probe(lambda request: httpx.Response(200, request=request, stream=body))

    assert caught.value.retryable is True
    assert body.closed


async def test_probe_requires_an_active_client() -> None:
    """The probe follows the client's existing lifecycle rule."""
    client = HermesAgentApiClient(_BASE_URL, _BEARER)

    with pytest.raises(RuntimeError, match=r"^HermesAgentApiClient is not active$"):
        await client.probe_toolsets()


def test_toolset_models_are_frozen_and_strict() -> None:
    """Direct construction follows the same rules as the wire."""
    toolset = HermesToolset(name="web", enabled=True, configured=True, tools=())
    with pytest.raises(ValidationError, match="Instance is frozen"):
        toolset.name = "file"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        HermesToolset(name="two words", enabled=True, configured=True, tools=())
    with pytest.raises(ValidationError):
        HermesToolset(name="web", enabled=True, configured=True, tools=("a b",))
    with pytest.raises(ValidationError):
        HermesToolset.model_validate(
            {"name": "web", "enabled": 1, "configured": True, "tools": ()}
        )
    with pytest.raises(ValidationError):
        HermesToolsets.model_validate({"toolsets": [toolset]})
