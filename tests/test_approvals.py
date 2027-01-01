"""Tool-approval event and answer contract tests."""

from __future__ import annotations

import asyncio
import json
import traceback
from typing import TYPE_CHECKING, cast

import httpx
import pytest
from pydantic import ValidationError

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
    HermesAuthenticationError,
    HermesContractError,
    HermesHttpStatusError,
    HermesTransportError,
    KeepaliveEvent,
    TerminalEvent,
    TerminalOutcome,
    UnreadableApprovalEvent,
    UnreadableApprovalReason,
    UsageEvent,
)
from hermes_agent_api_client.sse import async_decode_hermes_sse
from tests.helpers.hermes import (
    load_golden_bytes,
    partition_bytes,
    raw_json_object_sse_record,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterable

_BASE_URL = "https://hermes.example/p/beta"
_BEARER = "approval-bearer-canary"
_BODY_CANARY = "approval-body-canary"
_RUN_ID = "chatcmpl-run-canary"
_REQUEST_ID = "request-canary"
_GENERATION = 3
_DEADLINE_SECONDS = 10.0
_FINISH = b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'

# Values that would address another resource, or are not bounded visible ASCII.
_UNSAFE_IDENTIFIERS: tuple[object, ...] = (
    "",
    "x" * 257,
    "has space",
    "line\nbreak",
    "caf\N{LATIN SMALL LETTER E WITH ACUTE}",
    ".",
    "..",
    "a/../b",
    "a..b",
    "a/b",
    "a\\b",
    "a?x=1",
    "a#b",
    "a%2Fb",
    "C:evil",
    7,
    True,
)


async def _decode(chunks: Iterable[bytes]) -> tuple[object, ...]:
    """Decode one bounded stream into its public events."""

    async def source() -> AsyncIterator[bytes]:
        for chunk in chunks:
            yield chunk

    return tuple([event async for event in async_decode_hermes_sse(source())])


def _frame(**changes: object) -> dict[str, object]:
    """Build one complete approval frame with selected members replaced."""
    frame: dict[str, object] = {
        "run_id": _RUN_ID,
        "request_id": _REQUEST_ID,
        "execution_generation": _GENERATION,
        "description": "Unlock the door",
        "choices": ["once", "session", "always", "deny"],
    }
    frame.update(changes)
    return frame


def _record(document: object) -> bytes:
    """Encode one approval record."""
    return b"event: approval.request\ndata: " + json.dumps(document).encode() + b"\n\n"


async def _decode_approval(document: object) -> ApprovalRequestEvent:
    """Decode one approval frame from an otherwise ordinary stream."""
    event, terminal = await _decode((_record(document), _FINISH))
    assert terminal == TerminalEvent(outcome=TerminalOutcome.SUCCESS)
    assert isinstance(event, ApprovalRequestEvent)
    return event


def _traceback_text(error: BaseException) -> str:
    """Render an exception with every package frame's retained locals."""
    rendered = [*traceback.format_exception(error), repr(error)]
    cursor = error.__traceback__
    while cursor is not None:
        module = str(cursor.tb_frame.f_globals.get("__name__"))
        if module.startswith("hermes_agent_api_client"):
            rendered.append(repr(cursor.tb_frame.f_locals))
        cursor = cursor.tb_next
    return "".join(rendered)


def test_choices_offer_only_one_use_answers() -> None:
    """Session and permanent grants are deliberately not expressible."""
    assert {choice.name: choice.value for choice in ApprovalChoice} == {
        "ONCE": "once",
        "DENY": "deny",
    }


@pytest.mark.parametrize("bytewise", [False, True])
async def test_source_derived_approval_decodes_to_its_approved_facts(
    bytewise: object,
) -> None:
    """The complete v1.1.2 frame yields every display field and nothing else."""
    payload = load_golden_bytes("chat_completions/approval_request.sse")

    events = await _decode(partition_bytes(payload) if bytewise else (payload,))

    assert events == (
        ApprovalRequestEvent(
            run_id="chatcmpl-0123456789abcdef0123456789abc",
            request_id="5f0c2d8e9b7a4c31a6d2e4f80b9c1d37",
            execution_generation=3,
            description=(
                "Home Assistant: unlock the front door\n\tentity: lock.front_door"
            ),
            choices=(ApprovalChoice.ONCE, ApprovalChoice.DENY),
            kind="raw-kind-canary",
            command="raw-command-canary",
            why="raw-why-canary",
            effect=ApprovalEffect(
                action="raw-action-canary",
                recipients=("raw-recipient-canary",),
                account="raw-account-canary",
                reversible=False,
                unreadable=(),
            ),
            file_diff=ApprovalFileDiff(path="raw-path-canary", diff="raw-diff-canary"),
            jobs=(
                ApprovalJob(
                    index=1, name="raw-job-canary", summary="raw-summary-canary"
                ),
            ),
            runs_on="raw-machine-canary",
            boundary=ApprovalBoundary(
                host="tool_host",
                availability="configured",
                mounts=ApprovalBoundaryMounts(
                    scope="listed",
                    source="configured",
                    paths=("raw-mount-canary",),
                    host_access=True,
                ),
                network=ApprovalBoundaryNetwork(policy="on", source="configured"),
            ),
            timeout_s=300.0,
        ),
        KeepaliveEvent(),
        AssistantDeltaEvent(text="Unlocked."),
        UsageEvent(input_tokens=8, output_tokens=2, total_tokens=10),
        TerminalEvent(outcome=TerminalOutcome.SUCCESS),
    )
    assert b"raw-session-canary" in payload
    assert "raw-session-canary" not in repr([vars(event) for event in events])
    assert "canary" not in repr(events)


async def test_omitted_identifiers_are_none() -> None:
    """An older frame without the generation fence is still usable."""
    frame = _frame()
    del frame["request_id"], frame["execution_generation"]

    event = await _decode_approval(frame)

    assert event.request_id is None
    assert event.execution_generation is None


async def test_text_forms_hide_identifiers_and_description() -> None:
    """Logging an event cannot disclose what it identifies or describes."""
    event = await _decode_approval(_frame(description="description-canary"))

    for text in (repr(event), str(event), f"{event}", repr([event])):
        assert "canary" not in text


@pytest.mark.parametrize(
    "description",
    [
        "",
        "one\ntwo\tthree",
        "\N{LOCK} d\N{LATIN SMALL LETTER E WITH ACUTE}verrouiller",
        "x" * 1025,
        "x" * 100_000,
        "a\rb",
        "nul\0",
        "\x1b[31m",
        "\x7f",
        "\x85",
    ],
)
async def test_descriptions_are_preserved_exactly(description: str) -> None:
    """Text is never shortened, because that could hide what is approved."""
    event = await _decode_approval(_frame(description=description))

    assert event.description == description


@pytest.mark.parametrize(
    ("offered", "expected"),
    [
        ([], ()),
        (["session", "always"], ()),
        (["deny", "once"], (ApprovalChoice.DENY, ApprovalChoice.ONCE)),
        (["ONCE", " once", "later", "once"], (ApprovalChoice.ONCE,)),
        ([None, 1, ["once"], {"deny": 1}, "deny"], (ApprovalChoice.DENY,)),
    ],
)
async def test_unknown_choices_are_dropped(
    offered: list[object],
    expected: tuple[ApprovalChoice, ...],
) -> None:
    """Choices this client cannot express never raise and never appear."""
    assert (await _decode_approval(_frame(choices=offered))).choices == expected


def _without(name: str) -> dict[str, object]:
    """Build a frame that lacks one member."""
    frame = _frame()
    del frame[name]
    return frame


@pytest.mark.parametrize(
    "document",
    [
        [],
        "approval",
        *(_without(name) for name in ("run_id", "description", "choices")),
        *(_frame(run_id=value) for value in (*_UNSAFE_IDENTIFIERS, None)),
        *(_frame(request_id=value) for value in (*_UNSAFE_IDENTIFIERS, None)),
        *(
            _frame(execution_generation=value)
            for value in (-1, True, False, 1.0, "3", None)
        ),
        *(_frame(description=value) for value in (None, 7, ["x"])),
        *(_frame(choices=value) for value in (None, "once", {"once": True})),
    ],
)
async def test_malformed_approvals_are_unreadable(document: object) -> None:
    """A frame that breaks any rule is reported instead of being altered."""
    event, terminal = await _decode((_record(document), _FINISH))

    assert isinstance(event, UnreadableApprovalEvent)
    assert event.reason is UnreadableApprovalReason.MALFORMED
    assert terminal == TerminalEvent(outcome=TerminalOutcome.SUCCESS)


@pytest.mark.parametrize("name", sorted(_frame()))
async def test_duplicate_approved_members_are_unreadable(name: str) -> None:
    """An ambiguous approval is refused even when both values agree."""
    members = [(key, json.dumps(value)) for key, value in _frame().items()]
    members.append((name, json.dumps(_frame()[name])))
    record = raw_json_object_sse_record(tuple(members), event="approval.request")

    event, _terminal = await _decode((record, _FINISH))
    assert isinstance(event, UnreadableApprovalEvent)


def test_event_construction_follows_the_wire_rules() -> None:
    """Consumers' own test doubles cannot hold values the wire refuses."""
    event = ApprovalRequestEvent(run_id="run", description="Unlock", choices=())
    assert (event.request_id, event.execution_generation) == (None, None)

    with pytest.raises(ValidationError, match="Instance is frozen"):
        event.run_id = "other"  # type: ignore[misc]
    for change in (
        {"run_id": "a/../b"},
        {"request_id": "a?x=1"},
        {"execution_generation": True},
        {"execution_generation": -1},
        {"description": None},
        {"choices": ("once",)},
        {"choices": [ApprovalChoice.ONCE]},
    ):
        with pytest.raises(ValidationError):
            ApprovalRequestEvent.model_validate(
                {"run_id": "run", "description": "Unlock", "choices": (), **change}
            )


class _Body(httpx.AsyncByteStream):
    """Serve one response body and record reads and closure."""

    def __init__(
        self,
        *,
        close_failure: BaseException | None = None,
        close_delay: float = 0,
    ) -> None:
        self.close_failure = close_failure
        self.close_delay = close_delay
        self.closed = False
        self.read = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield private text that must never be retained."""
        self.read = True
        yield _BODY_CANARY.encode()

    async def aclose(self) -> None:
        """Record response cleanup and raise any configured failure."""
        self.closed = True
        await asyncio.sleep(self.close_delay)
        if self.close_failure is not None:
            raise self.close_failure


async def _respond(
    respond: Callable[[httpx.Request], httpx.Response],
    *arguments: object,
    **options: object,
) -> None:
    """Answer one approval through the public client and a controlled transport."""
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http_client,
        HermesAgentApiClient(_BASE_URL, _BEARER, http_client=http_client) as client,
    ):
        answer = cast("Callable[..., Awaitable[object]]", client.respond_to_approval)
        assert await answer(*arguments, **options) is None
        assert not http_client.is_closed


def _assert_private(error: HermesContractError) -> None:
    """Reject identifiers, credentials and bodies from all exception state."""
    assert error.__cause__ is None
    assert error.__context__ is None
    text = _traceback_text(error)
    for private in ("canary", "hermes.example", "request-", "chatcmpl"):
        assert private not in text


@pytest.mark.parametrize(
    ("choice", "options", "document"),
    [
        (
            ApprovalChoice.ONCE,
            {"request_id": _REQUEST_ID, "execution_generation": _GENERATION},
            {
                "choice": "once",
                "request_id": _REQUEST_ID,
                "execution_generation": _GENERATION,
            },
        ),
        (
            ApprovalChoice.DENY,
            {"execution_generation": 0},
            {"choice": "deny", "execution_generation": 0},
        ),
        (
            ApprovalChoice.DENY,
            {"request_id": _REQUEST_ID},
            {"choice": "deny", "request_id": _REQUEST_ID},
        ),
        (ApprovalChoice.ONCE, {}, {"choice": "once"}),
    ],
)
async def test_answer_sends_exactly_the_given_facts(
    choice: ApprovalChoice,
    options: dict[str, object],
    document: dict[str, object],
) -> None:
    """The body has no null or additional member, because Hermes refuses both."""
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, request=request, stream=body)

    body = _Body()
    await _respond(respond, _RUN_ID, choice, **options)

    (request,) = requests
    assert request.method == "POST"
    assert str(request.url) == f"{_BASE_URL}/v1/runs/{_RUN_ID}/approval"
    assert request.headers["Authorization"] == f"Bearer {_BEARER}"
    assert request.headers["Content-Type"] == "application/json"
    assert json.loads(request.content) == document
    assert set(request.extensions["timeout"].values()) == {_DEADLINE_SECONDS}
    assert body.closed
    assert not body.read


@pytest.mark.parametrize(
    ("arguments", "options"),
    [
        *(((value, ApprovalChoice.ONCE), {}) for value in (*_UNSAFE_IDENTIFIERS, None)),
        *(
            ((_RUN_ID, ApprovalChoice.ONCE), {"request_id": value})
            for value in _UNSAFE_IDENTIFIERS
        ),
        *(
            ((_RUN_ID, ApprovalChoice.ONCE), {"execution_generation": value})
            for value in (-1, True, False, 1.0, "3", 10**5000)
        ),
        *(((_RUN_ID, value), {}) for value in ("once", "session", "always", None)),
    ],
)
async def test_invalid_answers_fail_before_dispatch(
    arguments: tuple[object, ...],
    options: dict[str, object],
) -> None:
    """Nothing is sent unless every argument meets the contract."""
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, request=request)

    with pytest.raises(HermesTransportError) as caught:
        await _respond(respond, *arguments, **options)

    assert caught.value.retryable is False
    assert requests == []
    _assert_private(caught.value)


@pytest.mark.parametrize("character", list("!\"$&'()*+,-.:;<=>@[]^_`{|}~"))
async def test_accepted_run_ids_address_only_themselves(character: str) -> None:
    """Every permitted punctuation mark round-trips as one path segment."""
    paths: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, request=request)

    run_id = f"ab{character}c"
    await _respond(respond, run_id, ApprovalChoice.DENY)

    assert paths == [f"/p/beta/v1/runs/{run_id}/approval"]


@pytest.mark.parametrize(
    ("status_code", "error_type", "retryable"),
    [
        (302, HermesHttpStatusError, False),
        (400, HermesHttpStatusError, False),
        (401, HermesAuthenticationError, False),
        (403, HermesAuthenticationError, False),
        (404, HermesHttpStatusError, False),
        (409, HermesHttpStatusError, False),
        (503, HermesHttpStatusError, True),
    ],
)
@pytest.mark.parametrize("hooked", [False, True])
async def test_refused_answers_keep_only_their_status(
    status_code: int,
    error_type: type[HermesContractError],
    retryable: object,
    hooked: object,
) -> None:
    """A refusal is typed, sent once, and free of response text."""
    requests: list[httpx.Request] = []
    body = _Body()

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        response = httpx.Response(
            status_code,
            request=request,
            headers={"location": "https://hermes.example/canary"},
            stream=body,
        )
        if hooked:
            raise httpx.HTTPStatusError(
                _BODY_CANARY, request=request, response=response
            )
        return response

    with pytest.raises(error_type) as caught:
        await _respond(
            respond,
            _RUN_ID,
            ApprovalChoice.ONCE,
            request_id=_REQUEST_ID,
            execution_generation=_GENERATION,
        )

    assert type(caught.value) is error_type
    assert caught.value.status_code == status_code
    assert caught.value.retryable is retryable
    assert len(requests) == 1
    assert not body.read
    _assert_private(caught.value)


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError(_BODY_CANARY),
        httpx.ReadError(_BODY_CANARY),
        httpx.ReadTimeout(_BODY_CANARY),
        RuntimeError(_BODY_CANARY),
    ],
)
async def test_failed_answers_are_never_repeated(failure: Exception) -> None:
    """The server may have applied the answer, so only the caller can decide."""
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        raise failure

    with pytest.raises(HermesTransportError) as caught:
        await _respond(respond, _RUN_ID, ApprovalChoice.ONCE, request_id=_REQUEST_ID)

    assert caught.value.retryable is True
    assert len(requests) == 1
    _assert_private(caught.value)


@pytest.mark.parametrize("status_code", [200, 409])
@pytest.mark.parametrize("slow", [False, True])
async def test_cleanup_failure_does_not_hide_a_known_outcome(
    status_code: int,
    slow: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Once Hermes has answered, a failed or slow close changes nothing."""
    monkeypatch.setattr(
        "hermes_agent_api_client.client._APPROVAL_DEADLINE_SECONDS", 0.05
    )
    body = _Body(close_delay=1) if slow else _Body(close_failure=RuntimeError("canary"))

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, request=request, stream=body)

    outcome: int | None = 200
    try:
        await _respond(respond, _RUN_ID, ApprovalChoice.ONCE)
    except HermesHttpStatusError as error:
        outcome = error.status_code
        _assert_private(error)

    assert outcome == status_code
    assert body.closed


async def test_answer_has_a_total_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server that never responds cannot hold the caller."""
    monkeypatch.setattr(
        "hermes_agent_api_client.client._APPROVAL_DEADLINE_SECONDS", 0.01
    )

    async def stall(_request: httpx.Request) -> httpx.Response:
        await asyncio.Event().wait()
        raise AssertionError

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(stall)) as http_client,
        HermesAgentApiClient(_BASE_URL, _BEARER, http_client=http_client) as client,
    ):
        with pytest.raises(HermesTransportError) as caught:
            await client.respond_to_approval(_RUN_ID, ApprovalChoice.ONCE)

    assert caught.value.retryable is True
    _assert_private(caught.value)


async def test_cancelled_answer_stays_cancelled_and_private() -> None:
    """Task cancellation keeps its identity but none of the request state."""
    cancellation = asyncio.CancelledError()

    def respond(_request: httpx.Request) -> httpx.Response:
        raise cancellation

    with pytest.raises(asyncio.CancelledError) as caught:
        await _respond(respond, _RUN_ID, ApprovalChoice.ONCE, request_id=_REQUEST_ID)

    assert caught.value is cancellation
    assert "canary" not in _traceback_text(caught.value)


@pytest.mark.parametrize(
    "client_auth",
    [httpx.DigestAuth("user", "password"), httpx.BasicAuth("user", "password")],
    ids=["digest", "basic"],
)
async def test_injected_client_auth_never_applies_to_an_answer(
    client_auth: httpx.Auth,
) -> None:
    """A shared client's own auth cannot replay an answer or replace the bearer."""
    authorizations: list[str] = []

    def challenge(request: httpx.Request) -> httpx.Response:
        authorizations.append(request.headers["Authorization"])
        return httpx.Response(
            401,
            request=request,
            headers={"www-authenticate": 'Digest realm="r", nonce="n", qop="auth"'},
        )

    async with (
        httpx.AsyncClient(
            transport=httpx.MockTransport(challenge), auth=client_auth
        ) as http_client,
        HermesAgentApiClient(_BASE_URL, _BEARER, http_client=http_client) as client,
    ):
        with pytest.raises(HermesAuthenticationError):
            await client.respond_to_approval(_RUN_ID, ApprovalChoice.ONCE)

    assert authorizations == [f"Bearer {_BEARER}"]


async def test_answer_requires_an_active_client() -> None:
    """An inactive client refuses the call without retaining its arguments."""
    client = HermesAgentApiClient(_BASE_URL, _BEARER)

    with pytest.raises(
        RuntimeError, match=r"^HermesAgentApiClient is not active$"
    ) as caught:
        await client.respond_to_approval(
            _RUN_ID, ApprovalChoice.ONCE, request_id=_REQUEST_ID
        )

    assert "canary" not in _traceback_text(caught.value)
