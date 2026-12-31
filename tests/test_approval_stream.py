"""Approval pauses over a real local socket server and a mock transport.

Real sockets show read timeouts and task-bound scopes, which MockTransport
cannot. Timings keep Hermes's proportions at one hundredth of their length:
a 10 s keepalive, a 45 s read timeout, and a 120 s pause.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, cast

import httpx
import pytest

from hermes_agent_api_client import (
    ApprovalChoice,
    ApprovalRequestEvent,
    AssistantDeltaEvent,
    HermesAgentApiClient,
    HermesHttpStatusError,
    HermesTransportError,
    KeepaliveEvent,
    TerminalEvent,
    TerminalOutcome,
)
from tests.helpers.hermes import load_golden_bytes

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator

    from hermes_agent_api_client import HermesEvent

_KEEPALIVE_SECONDS = 0.1
_READ_TIMEOUT_SECONDS = 0.45
_PAUSE_SECONDS = 1.2
_TEST_DEADLINE_SECONDS = 10
_BEARER = "socket-bearer"
_RUN_ID = "chatcmpl-0123456789abcdef0123456789abc"
_REQUEST_ID = "5f0c2d8e9b7a4c31a6d2e4f80b9c1d37"
_GENERATION = 3
_REQUEST: dict[str, object] = {"model": "hermes", "messages": [], "stream": True}

_RECORDS = load_golden_bytes("chat_completions/approval_request.sse")
_APPROVAL_END = _RECORDS.index(b": keepalive\n\n")
_BEFORE_ANSWER = _RECORDS[:_APPROVAL_END]
_AFTER_ANSWER = _RECORDS[_APPROVAL_END:]


class _HermesServer:
    """Serve one approval conversation per connection on a loopback socket."""

    def __init__(self, *, keepalives: bool = True) -> None:
        self.keepalives = keepalives
        self.answered = asyncio.Event()
        self.stream_closed = asyncio.Event()
        self.answers: list[tuple[str, dict[str, object]]] = []
        self.keepalives_sent = 0
        self.base_url = ""

    @asynccontextmanager
    async def running(self, base_path: str) -> AsyncGenerator[None]:
        """Listen on an ephemeral loopback port for one test."""
        server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        port = cast("int", server.sockets[0].getsockname()[1])
        self.base_url = f"http://127.0.0.1:{port}{base_path}"
        self.stream_path = f"{base_path}/v1/chat/completions"
        self.answer_path = f"{base_path}/v1/runs/{_RUN_ID}/approval"
        try:
            async with asyncio.timeout(_TEST_DEADLINE_SECONDS):
                yield
        finally:
            server.close()
            server.close_clients()
            await server.wait_closed()

    async def _serve(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Dispatch one request by its exact path."""
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode()
            path = head.split(" ", 2)[1]
            length = next(
                int(line.partition(":")[2])
                for line in head.lower().splitlines()
                if line.startswith("content-length:")
            )
            body = await reader.readexactly(length)
            assert f"authorization: bearer {_BEARER}" in head.lower()
            if path == self.stream_path:
                await self._stream(reader, writer)
            elif path == self.answer_path:
                self.answers.append((path, json.loads(body)))
                self.answered.set()
                await self._reply(writer, b"200 OK", b'{"status":"resolved"}')
            else:
                await self._reply(writer, b"404 Not Found", b"{}")
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()

    @staticmethod
    async def _reply(writer: asyncio.StreamWriter, status: bytes, body: bytes) -> None:
        """Send one complete bounded response."""
        writer.write(
            b"HTTP/1.1 %b\r\nContent-Length: %d\r\n\r\n%b" % (status, len(body), body)
        )
        await writer.drain()

    async def _stream(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Send the approval, wait for its answer, then finish the turn."""
        writer.write(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + _BEFORE_ANSWER)
        disconnected = asyncio.create_task(reader.read())
        answered = asyncio.create_task(self.answered.wait())
        try:
            while not answered.done():
                done, _ = await asyncio.wait(
                    {disconnected, answered},
                    timeout=_KEEPALIVE_SECONDS,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if disconnected in done:
                    self.stream_closed.set()
                    return
                if not done and self.keepalives:
                    writer.write(b": keepalive\n\n")
                    self.keepalives_sent += 1
            writer.write(_AFTER_ANSWER)
            await writer.drain()
        finally:
            answered.cancel()
            disconnected.cancel()


@pytest.fixture(autouse=True)
def scaled_read_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten only the active-read limit, in proportion to the server."""
    monkeypatch.setattr(
        "hermes_agent_api_client.client._CHAT_STREAM_TIMEOUT",
        httpx.Timeout(5.0, read=_READ_TIMEOUT_SECONDS),
    )


async def _next(stream: AsyncIterator[HermesEvent]) -> HermesEvent:
    """Read one event in whichever task awaits this coroutine."""
    return await anext(stream)


async def _read_to_approval(
    stream: AsyncIterator[HermesEvent],
) -> ApprovalRequestEvent:
    """Read until the stream reports a blocked turn."""
    async for event in stream:
        if isinstance(event, ApprovalRequestEvent):
            return event
    raise AssertionError


async def _read_rest(stream: AsyncIterator[HermesEvent]) -> list[HermesEvent]:
    """Drain a stream, leaving out its keepalives."""
    return [event async for event in stream if not isinstance(event, KeepaliveEvent)]


def _assert_finished(events: list[HermesEvent]) -> None:
    """Require the ordinary answer that follows a resolved approval."""
    assert events[0] == AssistantDeltaEvent(text="Unlocked.")
    assert events[-1] == TerminalEvent(outcome=TerminalOutcome.SUCCESS)


@pytest.mark.parametrize("base_path", ["", "/p/beta"])
async def test_second_client_answers_while_the_first_stream_is_paused(
    base_path: str,
) -> None:
    """A long unread pause and a separate answer do not disturb the stream."""
    server = _HermesServer()
    async with server.running(base_path), httpx.AsyncClient() as http_client:
        async with HermesAgentApiClient(
            server.base_url, _BEARER, http_client=http_client
        ) as streaming:
            stream = streaming.stream_chat_events(_REQUEST)
            approval = await asyncio.create_task(_read_to_approval(stream))
            await asyncio.sleep(_PAUSE_SECONDS)
            assert server.keepalives_sent > _READ_TIMEOUT_SECONDS / _KEEPALIVE_SECONDS

            async with HermesAgentApiClient(
                server.base_url, _BEARER, http_client=http_client
            ) as answering:
                await answering.respond_to_approval(
                    approval.run_id,
                    ApprovalChoice.ONCE,
                    request_id=approval.request_id,
                    execution_generation=approval.execution_generation,
                )
            assert not http_client.is_closed

            _assert_finished(await asyncio.create_task(_read_rest(stream)))
        assert not http_client.is_closed

    assert server.answers == [
        (
            f"{base_path}/v1/runs/{_RUN_ID}/approval",
            {
                "choice": "once",
                "request_id": _REQUEST_ID,
                "execution_generation": _GENERATION,
            },
        )
    ]


async def test_stream_moves_between_three_tasks() -> None:
    """One task pauses the stream, a second resumes it, and a third closes it."""
    server = _HermesServer()
    async with (
        server.running("/p/beta"),
        httpx.AsyncClient() as http_client,
        HermesAgentApiClient(
            server.base_url, _BEARER, http_client=http_client
        ) as client,
    ):
        stream = cast(
            "AsyncGenerator[HermesEvent]", client.stream_chat_events(_REQUEST)
        )
        paused = asyncio.Event()
        finish = asyncio.Event()

        async def open_and_linger() -> None:
            """Outlive the pause, so a scope left on this task would cancel it."""
            await _read_to_approval(stream)
            paused.set()
            await finish.wait()

        opener = asyncio.create_task(open_and_linger())
        await paused.wait()
        await asyncio.sleep(_PAUSE_SECONDS)
        assert await asyncio.create_task(_next(stream)) == KeepaliveEvent()
        await asyncio.create_task(stream.aclose())
        finish.set()
        await opener

        await server.stream_closed.wait()
        with pytest.raises(StopAsyncIteration):
            await anext(stream)
        assert not http_client.is_closed


async def test_active_reading_has_no_total_deadline() -> None:
    """Keepalives sustain a consumer that keeps reading past the read limit."""
    server = _HermesServer()
    async with (
        server.running("/p/beta"),
        HermesAgentApiClient(server.base_url, _BEARER) as client,
    ):
        stream = client.stream_chat_events(_REQUEST)
        await _read_to_approval(stream)
        started = asyncio.get_running_loop().time()
        while asyncio.get_running_loop().time() - started < _PAUSE_SECONDS:
            assert await anext(stream) == KeepaliveEvent()

        server.answered.set()
        _assert_finished(await _read_rest(stream))


async def test_silence_during_an_active_read_times_out() -> None:
    """The read limit still protects a consumer from a dead connection."""
    server = _HermesServer(keepalives=False)
    async with (
        server.running("/p/beta"),
        HermesAgentApiClient(server.base_url, _BEARER) as client,
    ):
        stream = client.stream_chat_events(_REQUEST)
        await _read_to_approval(stream)
        await asyncio.sleep(_PAUSE_SECONDS)

        with pytest.raises(HermesTransportError) as caught:
            await anext(stream)

    assert caught.value.retryable is True


async def test_refused_answer_leaves_the_stream_open() -> None:
    """An answer for an unknown run fails without ending the paused turn."""
    server = _HermesServer()
    async with (
        server.running("/p/beta"),
        httpx.AsyncClient() as http_client,
        HermesAgentApiClient(
            server.base_url, _BEARER, http_client=http_client
        ) as client,
    ):
        stream = client.stream_chat_events(_REQUEST)
        await _read_to_approval(stream)
        with pytest.raises(HermesHttpStatusError) as caught:
            await client.respond_to_approval("another-run", ApprovalChoice.DENY)
        await client.respond_to_approval(_RUN_ID, ApprovalChoice.DENY)

        _assert_finished(await _read_rest(stream))

    assert (caught.value.status_code, caught.value.retryable) == (404, False)


class _MockTurn(httpx.AsyncByteStream):
    """Hold a mock response open until its approval is answered."""

    def __init__(self) -> None:
        self.answered = asyncio.Event()
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield the approval, then the rest of the turn once it is answered."""
        yield _BEFORE_ANSWER
        await self.answered.wait()
        yield _AFTER_ANSWER

    async def aclose(self) -> None:
        """Record response cleanup."""
        self.closed = True


async def test_mock_transport_supports_the_same_task_handover() -> None:
    """Consumers can exercise a full approval without a socket."""
    turn = _MockTurn()

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/p/beta/v1/chat/completions":
            return httpx.Response(200, request=request, stream=turn)
        assert request.url.path == f"/p/beta/v1/runs/{_RUN_ID}/approval"
        turn.answered.set()
        return httpx.Response(200, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as shared:
        base_url = "https://hermes.example/p/beta"
        async with HermesAgentApiClient(
            base_url, _BEARER, http_client=shared
        ) as streaming:
            stream = cast(
                "AsyncGenerator[HermesEvent]", streaming.stream_chat_events(_REQUEST)
            )
            approval = await asyncio.create_task(_read_to_approval(stream))
            async with HermesAgentApiClient(
                base_url, _BEARER, http_client=shared
            ) as answering:
                await answering.respond_to_approval(
                    approval.run_id, ApprovalChoice.ONCE
                )
            assert not shared.is_closed
            assert await asyncio.create_task(_next(stream)) == KeepaliveEvent()
            assert not turn.closed
            await asyncio.create_task(stream.aclose())
        assert turn.closed
        assert not shared.is_closed
