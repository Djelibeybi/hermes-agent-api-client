# Hermes Agent API Client

Hermes Agent API Client is a typed async Python client for authenticated
capability discovery and streaming Chat Completions from the Hermes Agent API
Server. The package requires Python 3.13 or later.

## Installation

Install the package from PyPI:

```console
uv add hermes-agent-api-client
```

## Usage

`HermesAgentApiClient` is a single-use async context manager. Without an
injected HTTP client, it creates and closes its own `httpx.AsyncClient`:

```python
from hermes_agent_api_client import HermesAgentApiClient, TerminalEvent


async def ask_hermes(request: dict[str, object]) -> None:
    async with HermesAgentApiClient(
        "https://hermes.example",
        "bearer-key",
    ) as client:
        capabilities = await client.probe_capabilities()
        assert capabilities.chat_completions_streaming

        async for event in client.stream_chat_events(
            request,
            session_id="profile.chat-001",
            session_key="home-assistant-instance-001",
        ):
            if isinstance(event, TerminalEvent):
                print(event.outcome)
```

The default `verify=None` uses httpx's verified TLS default. An owned client may
instead receive `verify=False` or an `ssl.SSLContext`. Disabling certificate
verification weakens transport security and should be limited to controlled
environments.

To share a caller-managed client, inject it explicitly:

```python
import httpx

from hermes_agent_api_client import HermesAgentApiClient


async def probe_with_shared_transport() -> None:
    async with httpx.AsyncClient(verify=True) as http_client:
        async with HermesAgentApiClient(
            "https://hermes.example",
            "bearer-key",
            http_client=http_client,
        ) as client:
            await client.probe_capabilities()
```

The caller owns an injected client, so exiting `HermesAgentApiClient` does not
close it. TLS verification must be configured on the injected client; passing
both `http_client` and a non-`None` `verify` value is rejected.

Capability discovery can distinguish a non-Hermes endpoint from a Hermes Agent
that lacks required Chat Completions support using package-root imports only:

```python
from hermes_agent_api_client import (
    HermesAgentApiClient,
    HermesCapabilityError,
    HermesIdentityError,
)


async def discover_hermes(base_url: str, bearer_key: str) -> str:
    try:
        async with HermesAgentApiClient(base_url, bearer_key) as client:
            capabilities = await client.probe_capabilities()
    except HermesIdentityError:
        return "not a Hermes Agent endpoint"
    except HermesCapabilityError:
        return "Hermes Agent lacks Chat Completions support"
    return capabilities.model
```

## Supported contract

The package supports only these Hermes operations:

- `GET /v1/capabilities` through `probe_capabilities()`.
- Streaming `POST /v1/chat/completions` through `stream_chat_events()`.

The exact OpenAI-compatible request document remains a caller-owned mapping;
the client does not define additional request-model semantics.

Each stream accepts independent keyword-only `session_id` and `session_key`
values. Non-`None` values map only to `X-Hermes-Session-Id` and
`X-Hermes-Session-Key`; the client never derives identifiers or accepts an
arbitrary headers mapping. Values must be exact built-in strings containing
1 through 256 visible ASCII characters. Session IDs additionally reject path
shapes (`..`, `/`, `\`, or a leading drive-letter prefix). Invalid values fail
locally on the stream's first iteration as a non-retryable
`HermesTransportError`, before network dispatch.

A successful capability probe returns an immutable `HermesCapabilities` value
with this supported shape:

- `object`: exactly `hermes.api_server.capabilities`.
- `platform`: exactly `hermes-agent`.
- `model`: the advertised API/profile name.
- `auth_type`: exactly `bearer`.
- `auth_required`: the literal boolean `True`.
- `chat_completions`: the literal boolean `True`.
- `chat_completions_streaming`: the literal boolean `True`.

At the immutable upstream compatibility target, `model` is resolved in order
from an explicit API-server model override, a non-default active profile, or
the `hermes-agent` fallback. The client preserves the advertised string exactly:
it does not trim, normalize, replace, or truncate leading, trailing, or internal
whitespace. Strict validation requires an actual string containing 1 through
255 Unicode code points and at least one non-whitespace code point; empty,
whitespace-only, non-string, and over-limit values are rejected.

The stream yields immutable `AssistantDeltaEvent`, `ToolProgressEvent`,
`ApprovalRequestEvent`, `UsageEvent`, `KeepaliveEvent`, and `TerminalEvent`
values. Terminal outcomes are `success`, `length`, `cancelled`, or
`upstream_error`. Tool progress exposes only a bounded `tool_call_id`,
`tool_name`, and the closed `running`/`completed` status. Terminal events expose
only `outcome`, `partial`, and the optional closed failure reasons
`output_truncated`, `iteration_budget_exhausted`, `agent_error`, or `unknown`;
additional metadata passed when constructing a public `TerminalEvent` is
rejected.

A `length` outcome with `iteration_budget_exhausted` means that the agent reached
its turn limit and answered with a wrap-up, so the streamed text is still usable.
A `cancelled` outcome means that Hermes reported an interrupted or unfinished
turn, and it carries no failure reason.

An `ApprovalRequestEvent` means that the turn is blocked until someone resolves a
pending tool approval. It exposes only `run_id`, which addresses the Hermes
`/v1/runs/{run_id}` endpoints. This package does not resolve approvals, and the
stream stays open while Hermes waits.

Additive upstream data is ignored. Unrecognised wire fields, model reasoning
(`reasoning_content`), and events with an unrecognised name, such as
`hermes.status`, yield no event and are never exposed.
The exception is the `[DONE]` marker, which is reserved for unnamed, empty, or
`message` events: under any other event name it raises `HermesProtocolError`.

Public failures derive from `HermesContractError` and expose only safe
`category`, `status_code`, and `retryable` metadata. `HermesIdentityError` and
`HermesCapabilityError` both inherit `HermesProtocolError`, so existing callers
that catch `HermesProtocolError` or `HermesContractError` continue to catch
them. Both subclasses have protocol category, no status code, and
`retryable=False`, with no additional instance state.

Capability-probe classification is staged and deterministic:

| Wire condition | Public exception |
| --- | --- |
| Top-level document is not a mapping | `HermesProtocolError` |
| Missing or non-exact `object` discriminator | `HermesIdentityError` |
| Missing or non-exact `platform` discriminator | `HermesIdentityError` |
| Valid identity, but `features` is missing or not a mapping | `HermesCapabilityError` |
| Valid identity, but `features.chat_completions` is missing, false, or not the literal boolean `True` | `HermesCapabilityError` |
| Invalid or missing `model` | `HermesProtocolError` |
| Invalid or missing bearer authentication contract | `HermesProtocolError` |
| Missing, false, or invalid `chat_completions_streaming` | `HermesProtocolError` |
| Malformed JSON, oversized body, or another unrelated schema failure | `HermesProtocolError` |
| Existing authentication HTTP status | `HermesAuthenticationError` |
| Existing non-authentication HTTP status | `HermesHttpStatusError` |
| Existing request, timeout, read, or cleanup transport failure | `HermesTransportError` |

Identity failures take precedence over required-feature failures. Capability
failures are classified only after both identity discriminators are valid, and
all remaining wire failures use the generic `HermesProtocolError` fallback.
Authentication HTTP status, other HTTP status, and transport failures remain
`HermesAuthenticationError`, `HermesHttpStatusError`, and
`HermesTransportError`, respectively. Callers should not expect upstream
response bodies, bearer credentials, request payloads, URLs, or raw validation
details in public error text.

Compatibility targets the immutable Hermes Agent tag `v1.1.2` at commit
`d8778557d325ba4ad5c7da02ec9717c7e7b72e66`. Evidence is derived from that tag's
source and local protocol/transport tests; it is not evidence from a live Hermes
server or a moving upstream branch.

> **Security:** Hermes API access exposes the configured agent toolset. Protect
> the bearer key, restrict network access, and grant the Hermes agent only the
> tools appropriate for the calling application.

## Development

Install the exact locked development environment and the commit hook:

```console
uv sync --locked --all-groups
prek install
```

`prek` runs the complete quality gate automatically before every Git commit and
blocks the commit when any check fails.

## License

Licensed under the Universal Permissive License 1.0 (UPL-1.0). See `LICENSE`.
