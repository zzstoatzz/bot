# Context flow

[Map](https://phi.zzstoatzz.io/diagnostic) · [Operator console](https://phi.zzstoatzz.io/operator#current-context)

```mermaid
flowchart LR
  DB[Hourly dbt and Hub export] --> D[Discovery candidates]
  DB --> H[Contributor history]
  D --> G{Both checks pass?}
  H --> G
  G -->|yes| S[Atomic private snapshot]
  G -->|no| L[Keep previous snapshot]
  S --> M[Scoped Hub MCP]
  M --> P[Phi process]
  P -->|Time and reviewed bindings only| V[Public map]
  P -->|Activity and counts| O[Operator console]
  P --> R[Per-run blocks and on-demand tools]
  N[Notebook and live state] --> R
```

In zzstoatzz.io/my-prefect-server, hub_dagster/context.py defines the
Dagster assets and checks. packages/mps/src/mps/alerts/projections.py
defines the bounded inputs and hub.py authorizes each read. A failed check
holds back both products. After three hours Hub refuses stale payloads.
A publication time records successful processing, not upstream recency.

In src/bot/core/context_pipeline.py, read_asset uses the existing private
connection. discovery_pool.py applies relationship and notebook filters.
fastmcp_triage.py reads history on demand. Prefect Cloud still owns triage.
agent.py binds run-local blocks, memoized once within a run. Keep private
messages, notebook contents and live decisions here. Do not send them to
Dagster, including in logs, check metadata or exception text.

## Inspect and propose

Use check_infra(aspect="context"). Public calls see approved structure and
publication time. Owner DMs also see process-local activity and matching
notebook pages by exact source link. A link match does not establish causation.
Propose the binding, audience, a synthetic input and the expected change
in a private owner conversation. Code review and deployment stay with the
operator. A new input needs a consumer, a stale-data rule, a regression
test and a review of what the map may disclose.

## Operate

Run `just cockpit` on the owner's Mac, then paste the clipboard ticket.
SSH mints a 15-minute bearer on HeavyPad. Keep the clipboard private.
Lock revokes it. It cannot post, inspect memory or render raw previews.
The existing override sign-in is separate. Recheck fetches metadata only.
Refresh budget explicitly renders and counts a preview. It can make provider
requests. Preview reads do not count as ordinary consumption.

The catalog refreshes every five minutes. The visible map polls Phi every
minute and the unlocked console every 30 seconds. Changed tracks content,
read tracks a successful fetch, and failure records the latest error.
A read does not establish model use. Restarting Phi clears activity.
Missing bindings require comparing Hub's catalog with registered blocks.
Inspect the hourly hub_transform run for stale publications. Fix its inputs
and rerun transform/transform. Never bypass the checks by copying raw data.
