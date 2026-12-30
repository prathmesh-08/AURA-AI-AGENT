# Day 23 - AURA Agent Reliability and Error Handling

## Summary

Day 23 adds safer failure handling without changing AURA's architecture or
successful API response shapes.

### Backend API handling

- Added a FastAPI validation exception handler that returns:
  - status `422`
  - `detail: "Invalid request data."`
  - a stable `error.code: "invalid_request"` envelope
- Added an unexpected-exception handler that returns a generic `500` response
  without stack traces or internal exception text.
- Existing route success payloads remain unchanged.
- Missing resources continue to use `404`, approvals use `409` when they are no
  longer pending, authentication uses `401`, and external/service failures
  use `502` where the route already had a downstream-service boundary.
- Database, Gmail, Calendar, and chat route errors are logged by error type only
  where practical, without logging credentials or private content.

### AI agent handling

- The Gemini client now rejects empty candidates and malformed content.
- Temporary Gemini failures are retried with bounded exponential backoff.
- Retry classification includes service unavailable, resource exhausted,
  timeout, HTTP 408/429/503, and HTTP 504 style failures.
- Permanent or malformed AI responses fail safely instead of fabricating data.
- Tool calls are handled independently so one tool failure does not terminate
  every tool result in the same agent turn.
- The workflow preserves execution traces and does not expose exception text.
- Side-effect operations remain approval-gated. Gemini or tool retries do not
  call Gmail send or Google Calendar create operations directly.

### Gmail and Calendar handling

- Existing Gmail OAuth scope and credential files were not changed.
- Existing expired-credential refresh behavior remains intact.
- Gmail and Calendar approval routes still require an existing pending preview
  and explicit approval.
- Approval failures return `502` and never report the external action as
  successful unless the API returned a usable draft or event ID.
- Automated tests do not call Gmail or create real Calendar events.

### Supabase and database handling

- Chat persistence failures are now inside the chat error boundary.
- A failed chat attempt attempts to remove the saved user message without
  exposing database details to the frontend.
- Task, activity, and chat routes use service-safe error messages.

### Frontend handling

- Backend requests now use a 30-second abort timeout.
- Connection failures and timeouts return clear user-facing messages.
- Existing `detail`, `message`, and nested `error.message` responses are
  normalized through a small safe parser.
- Chat input remains populated until the request succeeds.
- Chat, approval, and task submissions use loading guards to prevent repeated
  submissions while a request is pending.
- Successful task and approval payload handling remains unchanged.

### Secure logging

The backend now initializes application logging through
`app/core/logging_config.py`.

Logs include operation labels and exception type names for debugging. They do
not include credentials, bearer tokens, OAuth tokens, stack traces, email
bodies, or private response content. Gemini retry logs include only attempt
and wait metadata.

## Tests

Automated verification performed:

- Backend: `python -m unittest discover -v`
  - 32 tests passed
- Frontend: `npm test`
  - 4 test files passed
  - 14 tests passed
- Frontend: `npm run lint`
  - passed
- Frontend: `npm run build`
  - Next.js production build passed
- Pylance diagnostics on changed Gmail and reliability Python files:
  - no diagnostics reported
- `git diff --check`
  - passed

New backend coverage includes:

- safe validation and authentication responses
- unknown and failing tools
- limited Gemini temporary retries
- malformed Gemini response rejection
- missing agent and conversation state
- database insert failure rollback safety
- existing Gmail OAuth configuration and refresh behavior

New frontend coverage includes:

- nested safe error messages
- existing `detail` error responses
- safe fallback error messages

## Known limitations

- Live Gemini, Supabase, Gmail, and Calendar behavior must be checked against
  configured external credentials and network access.
- The frontend timeout is 30 seconds; slow but successful external operations
  may still require a manual retry if that timeout is reached.
- External-provider exception text is intentionally not returned to frontend
  users.
- This implementation does not add idempotency keys for unrelated side-effect
  operations. As a result, it intentionally does not retry Gmail or Calendar
  side-effect operations.

## Manual verification

1. Start the backend and frontend.
2. Verify invalid JSON or blank chat/task fields return clear `422` responses.
3. Verify unauthenticated API calls return `401`.
4. Trigger or disconnect an external service and confirm the dashboard shows a
   useful error rather than raw exception details.
5. Submit a chat message twice quickly and confirm only one request is active.
6. For a Gmail draft, prepare the preview, review it, and approve it only after
   confirmation. Confirm no email is sent.
7. For a Calendar event, prepare the preview and approve it only after
   confirmation.

## Human approval preservation

AURA's existing Gmail and Calendar human approval workflows remain intact.
The agent prepares pending previews only. Gmail drafts are saved only through
the existing approval route, and emails are never automatically sent.
