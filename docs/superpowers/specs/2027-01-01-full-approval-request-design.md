# Full Approval Request Design

The Hermes Conversation integration is getting a page where a person reads a whole
approval request and then approves or denies it. That page must never show a request
in part without saying so. Release 0.5.1 passes on only the description, the choices
and the identifiers.

Source of truth: Hermes v1.1.2 at `d8778557d325ba4ad5c7da02ec9717c7e7b72e66`.

## Decisions

### Every field is either shown, ignored by name, or reported

`ApprovalRequestEvent` carries each field that Hermes sends for display. A short list
of bookkeeping fields is ignored by name. Any other field name is reported in
`unrecognised_fields`, with a dotted path inside nested objects (`boundary.gpu`,
`jobs.owner`). The `edit` object is open-ended, so it is passed on whole as indented
JSON text and its members are never unrecognised.

Names are data from the server. Control characters and lone surrogates become
U+FFFD, a name is cut at 128 characters, and 50 names are kept, followed by `...` if
there were more.

### Missing and null members

Hermes's contracts type most optional fields as nullable, so null means omitted for
`approval_kind`, `command`, `why`, `effect`, `file_diff`, `jobs`, `runs_on`,
`boundary`, `edit`, `timeout_s` and `boundary.mounts.paths`. Null identifiers stay
malformed, as in 0.5.1.

Inside nested objects, only members with a default in Hermes's contract may be
missing: a job's `name` and `summary`, a file change's `partial`, and a mount's
`paths` and `host_access`. `Effect.to_wire` always sends `recipients` and
`unreadable`. Their absence would hide facts, so it makes the request malformed.

A repeated known member is ambiguous, so it also makes the request malformed.

### An unreadable request is an event, not a failure

`UnreadableApprovalEvent` replaces `HermesProtocolError` for an `approval.request`
that is malformed or too large. Framing stays in step because an event always ends at
a blank line, so the rest of the turn can still be read. A malformed request keeps
each identifier that is present once and valid. An oversized one has none, because its
content is discarded unread.

These still raise `HermesProtocolError`, because they break the stream and not the
request: an approval after the terminal event, a stream that ends inside an event, and
`[DONE]` under any event name other than `message`.

### Size

The limit of 1,048,576 bytes counts the whole event: every line, its line endings, and
the blank line that ends it. With CRLF endings, the last LF is not counted, because the
event is already complete at the CR.

The event name must come before the data, because only then is the larger limit known
to apply. If the name changes away from `approval.request` after an ordinary limit has
been passed, the stream fails as it would have without the larger limit.

Past the limit, only the position in the current line is tracked. Nothing is kept.

### Privacy

Every text field is left out of `repr` and `str`, and so is `execution_generation`.
The text of a validation error from these models never repeats the rejected input,
including an attempt to change a frozen model. Pydantic's structured `errors()` still
holds it. The decoder never lets a validation error out.
