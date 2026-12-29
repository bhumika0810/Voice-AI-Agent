# Integration design

How this agent would plug into an existing booking platform. This is a design only; none of it is built here. The platform stays the owner of bookings, and the agent keeps its own copy to work on.

```mermaid
flowchart LR
    P[Booking platform] -- "signed webhook: visit.created / updated" --> W[Webhook receiver]
    W --> I[(webhook_events)] --> Q[[Job queue]] --> A[Agent graph]
    A <--> T[Telephony provider]
    A <--> L[LLM]
    A --> D[(PostgreSQL)] --> O[(outbox)] --> S[Sender]
    S -- "REST + Idempotency-Key" --> P
    S -- retries used up --> X[[Dead-letter queue]] --> H[Human queue]
    A --> H
```

**APIs**

| Direction | Call | Purpose |
|---|---|---|
| Agent → platform | `GET /visits?date=` | Load tomorrow's visits every evening |
| Agent → platform | `GET /slots?date=` | Check real availability before offering a slot |
| Agent → platform | `PATCH /bookings/{id}` with `If-Match: <version>` | Confirm, move or cancel. A 409 means someone else changed it: reload, then offer again |
| Agent → platform | `POST /bookings` | Book a waiting-list customer |
| Platform → agent | `GET /calls/{id}` | Outcome, reason and transcript link |

**Webhooks**

- Incoming: `visit.created`, `visit.updated`, `visit.cancelled` from the platform; `call.answered`, `call.no_answer`, `call.keypress`, `call.speech` from telephony.
- Outgoing: `visit.confirmed`, `visit.moved`, `visit.cancelled`, `case.needs_human`.
- Each body is signed with HMAC-SHA256 over timestamp and body. The receiver rejects a bad signature or a timestamp older than 5 minutes, stores the event, answers 200 at once and does the work from the queue.

**Idempotency.** Webhooks can arrive twice, so `webhook_events.event_id` is unique and a repeat is ignored. Every write to the platform carries an `Idempotency-Key` of `call_id + action`, so a retry cannot book twice.

**Tables added** to the ones in `sql/schema.sql`

| Table | Main columns |
|---|---|
| `external_ids` | our_id, platform_id, kind, version |
| `webhook_events` | event_id (unique), type, body, received_at, processed_at |
| `outbox` | id, idempotency_key (unique), request, attempts, next_try_at, status |

The outbox row is written in the same transaction as the booking change, so an update is never lost between the two systems.

**Failure handling**

| Failure | What happens |
|---|---|
| Platform API slow or 5xx | Retry after 1, 5, 30 and 120 seconds, then dead-letter queue and a human case |
| Platform 4xx other than 409 or 429 | No retry; straight to the dead-letter queue, because repeating it cannot help |
| Telephony down | Stop dialling and export a manual call list, leaving out do-not-call customers |
| LLM down | Key presses still work. Anything spoken goes to the human queue, and danger keywords still trigger the safety message |
| PostgreSQL down | Stop dialling: without it we cannot check do-not-call or book safely |
| MongoDB down | Queue the logs and carry on; bookings do not depend on it |
| Nightly check | Compare both sides' bookings for tomorrow and send differences to a human |
