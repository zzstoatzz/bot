# Architecture

Phi is one PydanticAI agent with several entry points. Each assembles `PhiDeps`,
a task and contextual evidence, then calls `agent.run()`. Actions happen through
tools within that run; the returned text is a logging summary. The reviewed
[architecture model](architecture-map.md) and source inventory are at `/architecture`.

The [memory and context map](memory.md) explains every surface's purpose and
origin. [System prompt](system-prompt.md) describes current injection; [safety](safety.md)
describes enforcement. Runtime workflows live in `skills/`; operator tooling lives
in `.agents/skills/`, with a `.claude/skills` discovery symlink for Claude Code.

## Entry points

| Path | Trigger | Work |
|---|---|---|
| Notifications | Poll tick, 10 seconds by default | Read a batch of received events and decide what each exchange needs |
| Operator DM | Incoming messages in the private operator conversation | Interpret the specific request; respond privately when useful |
| Cycle | Configured operator-local thought slots | Choose among due reviews, actionable goals and practices; at most one public composition or none. The 3am slot on `speculation_weekdays` is a speculation pass instead (`core/speculation.py`) |
| People | A subset of thought slots | Read people and their work |
| Daily reflection | Configured operator-local reflection hour | Reflect on the day and update changed goal state |
| Bio | First unpaused tick when due, then every 24 hours | Review profile description; include avatar/header review weekly |
| Ecosystem | Authenticated Prefect signal on `/api/control/ecosystem` | Fixed project and link format. Wake Phi once per project and URL; she reads the link and decides whether the operator hears about it. |
| Network activity | Five-minute external Prefect watcher | Investigate sustained activity above twice the hourly baseline; one wake per episode |
| Alert | Logfire webhook or watched relay incident; hourly alert reconciliation | Inspect the incident with fresh workload context |
| Private Platform mode | Loopback MCP Events and a durable cursor | Replace the direct alert receiver and review locally without tools |
| Private noti watch | Zig MCP cursor, every ten seconds | Classify privately; after trial and enablement, wake Phi with each actionable interruption |
| Failed automatic recovery | Private MCP event from the Prefect alerts server | Recheck Pollz and wake Phi if it is still down |
| Typeahead search | Failed searches start, change label or stop on `/health/search`, observed every minute | Read `[TYPEAHEAD SEARCH]` with the private conversation and decide whether the operator should hear about it |
| Pull review | Explicit review trigger | Read and review the identified patch |
| Chicken scout/precheck | External Prefect schedules/control triggers | Assess the current play-money market and act within trade restrictions |
| Publication curation / likes review | External weekly triggers | Curate recommendations / revisit likes and chosen works for writing practice |
| Editorial | External daily trigger | Research developments, preserve sources and update Coral context |
| Character retrospective | External monthly trigger | Review the stored SELF account; keeping it unchanged is valid |
| Extraction | Daily reflection processing | Extract observations from unprocessed exchanges |

The bot's `notification_poller.py` owns local polling and due-time decisions;
`my-prefect-server/prefect.yaml` owns external schedules. Refer to those sources
for exact hours. Slot state seeds from history to avoid deploy-triggered repeats.
Logfire incidents replaced the separate Prefect failure monitor; there is no
second failure-polling schedule to configure.

Watchers never write to the operator. Each one hands Phi a signal through
`services/signals.py`, which wakes her once per key and marks it seen only
after her run finishes. She decides what it means and, if he should hear about
it, writes to him with `report_operator`. `tests/test_signals_only.py` fails if
anything outside her tools calls the functions that send DMs.

The provider watch (`core/provider_watch.py`) reads evergreen's `/providers`
every five minutes. Each Fly incident or maintenance that reaches the
operator's checks is offered to Phi once. Pause, voice reset and operator
override silence it.

When the operator DMs Phi, the poller reacts 👀 to his newest message before
her run starts. It is a receipt: it does not use the turn's one reply, and it
is skipped when she has already reacted to that message.

Bio work runs in a tracked background task and never blocks startup. Its timeout
is three minutes, or ten when image review is due. Failed writes preserve the
existing profile; failed image-review passes remain due. Last completed review
state persists across restarts. Pause, voice reset and operator override apply.

Scheduled Top Chicken reviews read the round and wallet at the existing wake. A
flat wallet and an explicitly absent, locked or settled round end the pass.
Otherwise the review receives the market report built from those same reads.

## Notification and evidence flow

Notifications are captured before filtering or hydration. The handler groups
received events into a batch, fetches thread/author context and builds verified
reply references. Dynamic context adds relevant per-person and episodic history.
Phi calls tools; confirmed results and exchanges are recorded separately from
her summary of the run. Scheduled summaries retain work that produced no post.

New signals are facts to judge. Entry-point tasks identify the current activity;
block headers explain evidence and limits; tool descriptions and runtime skills
own procedure. A quiet run can be complete. The posting boundary independently
checks contact, prior coverage and public delivery, including all split parts.

## Reviewing workarounds

Run [friction.sql](../deploy/logfire/friction.sql) in the infra Logfire project
over the period of interest. It ranks keys by distinct traces and shows the
latest obstacle, workaround, deployed revision and trace ID. Open that trace
to verify what happened. Phi chooses the key, so the same problem can split
across different names.

`report_friction` emits a `phi.friction` event under the existing trace retention
policy. It creates no ticket, DM or memory entry. The tool declines private
and permissioned runs and observes the operator override. Use `report_operator`
when an incident needs operator action.

The 21:00 operator-local cycle reads up to 30 keys seen in the last 26 hours
with distinct trace counts over seven days and the latest trace ID. The overlap
covers daylight saving changes and late indexing. A failed read asks Phi to
check traces directly. An empty result adds nothing. Phi checks the evidence
and prior delivery before deciding whether a significant unresolved issue
warrants a private `note:friction-<issue>` report. The normal policy review,
override and delivery journal still apply. Manual cycles omit this review.

## Models and cache

With `COMMONS_API_KEY`, `ask_commons` sends one standalone public question to
the agents pool at commons.waow.tech. The operator override and private
context each disable it. Rotate Phi’s own key before its 30-day expiry.
The pool has no automatic fallback or role in the model selection below.

| Setting | Agents | Default |
|---|---|---|
| `agent_model` | Main Phi | `openrouter:deepseek/deepseek-v4.1-flash` |
| `memory_review_model` | Private source-checking notebook review | `openai-responses:gpt-6.1-terra` |
| `policy_model` | Independent policy judge | `openai-responses:gpt-6.1-terra` |
| `extraction_model` | Reconciler, posting inventory and post-topic labels | `openai-responses:gpt-6-luna` |

Settings hold full provider/model identifiers. The `openai-responses:` prefix
selects the API needed for the configured reasoning/structured-output agents.
The notebook review uses a separate model and Phi’s live personality with only source
readers and notebook tools. Provider credentials and helper-model choices are independent.

`model_cache_settings` supplies Anthropic's 1-hour tool/instruction and 5-minute
message TTLs, or OpenAI's stable prompt-cache key. OpenRouter's DeepSeek
caches prefixes on its own and takes no cache settings. Context is memoized per run;
provider-reported accounting is observed, not inferred from configuration.
Switching models does not rewrite Phi's PDS personality or share caches.

MCP clients are fresh per run. Tool filtering and deferral live in `core/mcp_tools.py`;
[MCP integration](mcp.md) describes their families and failure handling. Skills
load procedural guidance on demand. Native tools and their risk declarations
are introspected for the cockpit and the policy judge. Read-only context previews,
offered-tool listings and budget assembly live in `core/context_diagnostics.py`;
they reuse the agent's registered blocks and MCP construction rather than
maintaining another prompt or tool catalogue.

## Identity and authority

Phi owns her live personality revisions, public writing and library. SELF and
goal scope changes retain their operator gates. Phi may retire expired goals during cycles and reflection. A private operator request is
sufficient for `_is_owner`; existing public approval remains supported in an
unmixed batch. This establishes participation, not cryptographic action-bound
approval. The request still determines the authorized action and target.
Contact with someone else is a separate judgment. See [operator workflow](internal/operator-workflow.md).

Phi requests and reviews maintenance; Gardener is the maintenance identity;
Pi is its coding harness. Prefect orchestrates the workflow, currently using
exe.dev for the Gardener route, and Aperture supplies inference. Trusted workflow
code holds publishing credentials. The operator authorizes merging; a harness
response or completed run is not proof of publication, merge or deployment.

## External state producers

`my-prefect-server` builds relationship summaries/likes observations, the atlas
and the docket. Atlas projects memory and public records; docket proposes optional
work from that projection. They are available explicitly rather than injected
into every conversation. Phi alone authors and maintains her Semble library.

Coral discovers patterns of attention and consumes Phi's factual editorial
context. Phi's articles and public source library remain distinct from that
feedback channel. The weekly likes review includes active influence links and who selected them. Phi chooses what to read. The proposed background reader remains separate.

The TypeSafe client in `services/typesafe.py` selects relevant market heuristics
against a current snapshot. `core/chicken_strategy.py` owns those questions and
PDS rule records. The shared client makes no automatic retries and closes at
shutdown. Selection failures are explicit; they do not append the old doctrine.
Trade restrictions are enforced by the trade tool, outside heuristic retrieval:
`place_chicken_trade` refuses a buy that could leave cash under the $500 ruin floor.

`core/chicken_history.py` keeps a local copy of settled market rounds in
`/data/chicken_history.sqlite3`: each round's result, its published top 25 and
their price/likes charts, fetched once at a pace the market's small API can take.
Syncs run one at a time. They store a round only if its result lists
`top_traders`, because the site keeps settling and charting rounds while
trading is closed.
`core/chicken_backtest.py` replays a parametric policy over that copy with a fill
model fitted from live quotes, and scores it walk-forward: tuned before a holdout,
judged only on it. Phi reaches it through `backtest_chicken_policy`. Only the
final top 25 of a past round have public charts, so replayed candidates are
biased toward names that finished well; the report says so.

## Soundings sessions

On HeavyPad run `deploy/heavypad/studio study` for private reading,
`imagine` to consider a piece, or `develop` to work from the latest
music/idea revision. Each is an independent, bounded session using the
deployed image. Each may pass. A pass leaves prior work intact. Check the
revision before starting development. A free-text argument is a separate
operator commission. A new selection records its source in takes.db.
An alternative for matched listening is optional. Neither is approval.

The host operator invokes deploy/heavypad/studio track TAKE REQUEST after
authorization. Track retries reuse the reserved WAV, rkey and record. A pending
write only checks the PDS. If the record is absent, investigate the failure
before clearing the pending state. Check playback, then invoke the same command
with article instead of track. The article and fm.plyr.track share a record
key in different collections. /music/KEY renders the public blog document
with the Next player. The GreenGale reader receives links to both.
STUDIO_MODEL selects an existing provider for this one session.

For corrections use revise-article with the same arguments. The revision
preserves publication identity, requires the prior CID and repeats review.

## Human listening

For a whole-track comment with no approval change, pipe text to
`deploy/heavypad/studio feedback TAKE note`. To hold a take, pipe the observation to
`deploy/heavypad/studio feedback TAKE hold`. Use `approve` only when the
operator explicitly wants that exact take released. Keep listener remarks
private. The next composer sees both whole-take and timestamped observations.
A held or unreviewed selection cannot start a public release. Revising a
published article does not republish audio.

Soundings uses the same gain and PCM encoder for previews and reservations.
Meter the decoded reservation again before a new upload. Full-scale PCM,
true peak reaching 0 dBTP or no measurable gated signal stops publication.
Stereo balance, mono cancellation and band shares are listening prompts.

### Private practice

Pipe one learning goal (up to 600 characters) into
`deploy/heavypad/studio goal set`. Use `clear` as input to retire it.
`deploy/heavypad/studio goal` shows the current direction and ten most
recent study references. Run `study` for an on-demand session. The sound
lab uses the render engine's dry note path, without arrangement, send or
master gain. Its measurements describe the signal. A human still needs
to listen to judge whether a change helps. No periodic job runs.

### Replace a published Soundings take

Pass a JSON Revision from bot.music.replacement on stdin to
`deploy/heavypad/studio revise-release`. Supply previous and take IDs,
sha256 of the approved WAV, article_cid of the reviewed public essay,
the exact approved article (title, introduction, paragraphs) and request.
This command is for the original artist and a matching public Soundings
pair only. It retains prior versions locally. The regular track command
refuses to mint another key for a descendant of a reserved take.

The PDS commits both updates together using applyWrites with swapCommit.
The appview and player can catch up separately. Verify both. If a reply
is lost, repeat the identical input to reconcile. Conflicting records
require review. Never replace the reservation to force a retry.

### Open music research

Run `deploy/heavypad/studio research` for a subject Phi chooses, or append
a public topic as an argument. Only that session receives the existing
Tavily key. A run can follow its own leads across the web. Only pages read
in that run can become citations. The host saves the resulting private note
for later study. There is no recurring job or publishing step.
