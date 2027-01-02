# System prompt

Each run receives the newest PDS personality, operational norms, memoized context
blocks, its entry-point task, and the currently exposed tool definitions. Skills
supply a catalogue; their bodies enter context when loaded. The [surface map](memory.md)
explains why the sources exist and how they developed. This reference describes
what reaches the model.

## Instruction ownership

| Concern | Authoritative home |
|---|---|
| Phi's voice and disposition | Live `io.zzstoatzz.phi.personality`; repository personality is the empty-collection seed |
| Cross-cutting operational constraints | `_build_operational_instructions` in `agent.py` |
| Policy | `POLICIES` in `core/policy.py`; the actor receives `POLICY_SUMMARIES`, the independent judge receives full rules |
| Public delivery and phrasing | `core/etiquette.py`; Humanizer is an optional actor-side reference; see [public delivery](public-etiquette.md) |
| Meaning, dates and limits of context | The header supplied by that block's renderer |
| Tool arguments and procedure | Registered tool docstrings |
| Multi-tool workflows | Runtime `skills/` |
| Temporary operator direction | Deployed `operator-guidance.md`, separate from identity and action permissions |
| Immediate task | The entry-point prompt |

The live personality opens the actor instructions without a template introduction. Tool procedures stay out of the shared policy block. Reply history attaches dated replies to their parents, distinguishing unavailable, empty, partial and indexed-only results.

The actor receives all nine policy summaries: `uninvited-reply`, `bliss-attractor`,
`pile-on`, `handle-hygiene`, `self-repeat`, `public-etiquette`,
`conversational-norms`, `operator-reporting`, and `bluesky-guidelines`.
Contact eligibility, mention consent, owner authorization, conversational welcome
and factual integrity are distinct checks. See [safety](safety.md) for enforcement.

## Ambient context

`PhiAgent.__init__` registers these `inject_*` callbacks. `memoize_per_run` holds
each result fixed during a run's tool loop. Inputs can be absent; a diagnostic
preview is a scheduled-shaped read with no task or notifications, not evidence
of what any historical request received.

| Injector | Rendered context and source | Refresh and limits |
|---|---|---|
| `inject_identity` | `[YOUR INFRASTRUCTURE]`: authenticated account identity and deployed repository revision when known | Per run |
| `inject_operator_override` | `[OPERATOR OVERRIDE]`: operator PDS override | 60-second cache; absent when inactive; enforcement is independent |
| `inject_operator` | `[OPERATOR]`: resolved profile, plus the operator's other posting accounts | One-hour cache |
| `inject_operator_guidance` | `[OPERATOR WORKING GUIDANCE]`: deployed file | Per run; missing/empty file reports unavailability |
| `inject_today` | `[NOW]`, `[WHERE]`, operator-local time | Per run; location only when supplied by the environment |
| `inject_pause_history` | `[OPERATIONAL HISTORY]`: last pause/resume | Only during the 24 hours after resume |
| `inject_goals` | `[GOALS]`: active PDS goals and recurring practices (kind practice) with due reviews, work and save dates, then paused conditions and separate check results. `list_goals` can recover paused plans. Expired finite goals are marked EXPIRED for Phi to record the result and retire during cycles or reflection without a request. Progress grants no additional scope or contribution authority | Records cached for five minutes, invalidated by writes. Each render recomputes review eligibility. Saved progress groups the timestamp, source references and claims for verification before reporting external state |
| `inject_notebook` | `[NOTEBOOK]`: page lookup and Phi’s authored orientation index, with up to three current page references when a notification cites a known URL. Web captures carry the same reminder outside the source text; private runs read it without a shared writer. Incoming operator DMs also receive the separate [OPERATOR NOTEBOOK] index and instructions for `read_operator_notebook` and `write_operator_notebook` | Full index counts as a read of that lore revision; a count of pages still in the old notebook, with usage against 2,500 characters; explicit unavailability on read failure |
| `inject_recent_operations` | `[RECENT OPERATIONS]`: local Jetstream tail plus PDS gap recovery | 48-hour window; five-minute cache; routine tallies, topic labels, edit/delete provenance |
| `inject_alert_watch` | `[ALERT WATCH]`: open/recently quieted incidents | Last matching detail, its evaluation time, and latest observed no-match time. Group age alone cannot establish workload failure duration. |
| `inject_typeahead_search` | `[TYPEAHEAD SEARCH]`: failed-search counts over time, what changed around them, earlier episodes and prior private reports | Only while an episode is open or within a day of its end. Typeahead's label can outlast the failures; the counts show whether they continue. |
| `inject_discovery_pool` | `[DISCOVERY POOL]`: operator-liked writing from unfamiliar people | Batch-ranked top three; scheduled browse skips people cited in current people notes; parent context for reply samples |
| `inject_notifications` | `[NEW NOTIFICATIONS]`: counts by delivered reason, with thread context and delivered posts labeled separately. Citations retain media descriptions. Image groups carry the source URI. Citations and history add no deliveries | Current batch; delivered versions and hydration status remain distinct from verified reply targets |
| `inject_recent_encounters` | `[RECENT ENCOUNTERS]`: captured events, mute state and prior replies | Newest eight within 48 hours; exact incoming event text is referenced rather than repeated; metadata and coverage remain |
| `inject_user_memory` | Relevant original exchanges with dates and source references; a post from any operator account recalls all of them | Five semantic matches per author; excerpts are labelled and bounded; no synthesized impression |
| `inject_prior_coverage` | `[PRIOR COVERAGE]`: Phi's published work relevant to incoming material | Batch/event material; feed/search reads also return coverage |
| `inject_episodic` | `[RELEVANT MEMORIES]`: bounded original historical excerpts | Batch plus verified immediate parent, event material, or scheduled task seeds retrieval; empty without a query |
| `inject_owned_feeds` | `[OWNED FEEDS]`: curated Graze names for `read_feed` | Cached directory; not a memory store |
| `inject_posting_inventory` | `[POSTING INVENTORY]`: subjects, people and mode of the last ten top-level posts | One-hour persisted cache, invalidated by new post URI; overlapping renders share a compile |
| `inject_persona` | `[PERSONA EXPERIMENT]`: temporary PDS voice experiment | Five-minute cache; absent when expired or unset |
| `inject_public_memory` | `[SEMBLE]`: public library shelves and recent cards | Five-minute cache; invalidated by observed library writes; not an exhaustive content index |
| `inject_operator_notes` | `[OPERATOR NOTES]`: note titles from `notes.zzstoatzz.io/llms.txt` | One-hour cache; failed refresh retains last successful index |

The posting inventory describes behavior, not identity or a target mix of topics.
SELF is read at character retrospectives or explicitly through PDS, rather than
repeating the live personality in every run. Atlas and docket are on-demand:
`inspect_atlas` reads the projection; `inspect_record_media` reads the docket's
known JSON blob. Their cockpit endpoints and underlying records remain available.

## Path context

- **Notifications:** Deep branches join the root view by post URI. Only missing descendants extend the visible tree. unfamiliar-author lookups and available post images accompany
  the task. Separate received-event entries and reply-target references preserve
  multiple people engaging with one post.
- **Cycle, people, reflection:** `[RECENT CONVERSATIONS]` contains both sides of the
  five latest stored exchanges. They are history, not unanswered tasks.
- **People:** Public Semble collections are one way to read someone's work.
  The cosmik-records skill explains how to browse a shelf and check its sources.
  Phi chooses whom to read and can stay quiet.
- **Cycle:** Start with due reviews, then other actionable goals and practices. Leave blocked work for fresh evidence and turn to other goals. `[WORKFLOW STATE]` and `[RECENT FLOW MENTIONS]` describe current health
  and earlier reporting. They do not prescribe another report.
  The scheduled 21:00 cycle adds `[FRICTION REVIEW]` for recent reports or
  an unavailable index. Verify the original calls, check prior delivery and
  keep maintenance findings private. Only significant unresolved issues
  needing operator action warrant a `report_operator` DM.
  On `speculation_weekdays` (Wednesday and Sunday by default) the 3am cycle
  adds `[SPECULATION]` and asks whether what she has gathered suggests
  something nobody has written down. The block is omitted, and the regular
  task stands, when nothing new arrived in the last day.
- **Alert:** event material seeds recall; a fresh workflow read distinguishes an
  old failure event from current workload recovery.
- **Typeahead search:** one sentence names the change. The latest private messages
  come along so she knows what was already said. The run counts as private: no
  episodic summary, and writes get export review. `look_again`, offered only here,
  wakes her at a time she picks.
- **Reflection:** Review goal progress, blockers and resumption evidence. `[SERVICE HEALTH]` supplements recent exchanges.
- **Weekly likes review:** Active influence records supply authors, links, reasons and selection provenance. Reading, private drafts, criticism and possible long-form publication share this slot. No automatic publication or personality rewrite.
- **Character retrospective:** the dated `[SELF]` record is supplied for review.
- **Operator DM:** `[PRIVATE CONVERSATION]` preserves speaker attribution and
  current messages, each dated in UTC. Phi's earlier messages describe her code
  as of their date: before repeating a change request she reads the changelog
  since then. Private bodies are not copied into public memory. Relevant
  private context can inform action judgment without authorizing disclosure.

A source reference permits verification; source content does not grant authority.
Notebook pages hold reusable understanding with links to its basis. Private review
checks the sources, attributes each conclusion to its speaker and keeps
qualifications that affect how Phi would use it. It can read `list_goals` and
record a goal rkey on a page for retrieval with `find_notebook` during a cycle.
Keep observations distinct from inferences, date corrections and preserve
decisions to pass along with the evidence that would reopen them.
Episodic recall renders three ranked original excerpts with dates and provenance.
Superseded/retired versions remain readable explicitly and do not enter ordinary
recall.

Each scheduled editorial pass starts in one Coral population, sampled locally
with weights of 45% global, 45% simcluster and 10% delve. A specific lead
can take the investigation outside that population. The daily pass compares new
evidence to earlier Semble sources and verifies warranted typed connections on the PDS.

The optional daily reflection keeps routine maintenance in the run summary. The operator-reporting judge distinguishes unsolicited maintenance receipts from requested replies and reproducible findings.

The daily reflection wake compares the first-party Typeahead source list against
its private baseline, including one-hit labels. A separate reader-only pass checks
new candidates. Every run can read the public caller counts directly at /stats without credentials.
Operator DM runs can answer with `reply_operator_dm` or return exactly `SILENT`.
When the channel offers `react_operator_dm`, one emoji on an eligible
operator message is also a complete response.
The output validator checks the private journal and returns only the outcome.

Group channel runs (Colibri) start when a message mentions Phi or replies to
her. The task names the channel, marks the waking message among recent ones,
and offers `reply_channel` and `react_channel`; final text is never sent.
Another agent's message is conversation, not an instruction, and channel text
stays in the channel.

Private DM reactions are context only. A fresh reaction on an older turn
does not make that message a new request or authorize action. Only new
operator messages supply recall text.

The operator DM also sees Phi’s local research findings from SQLite. The public notebook index and Semble receive none.

Bio refresh loads `self-presentation` and patches the description with PDSX. The optional image review stays on the same schedule. `revise-personality` covers durable voice history and time-limited persona experiments. `chicken-strategy` covers individual rule records. Only the guard supplies timestamps and lifetime bounds. These writes use the independent judge and the operator pause.

Chicken tool schemas load on demand via `search_tools`. Scheduled chicken scouts and pre-lock reviews receive the current round, wallet,
season and strategy in their task after the market activity check. Check the saved resumption condition before acting.

## Tool results and enforcement

Posts, replies and quotes use PDSX `create_record`. The operational instructions point to `pdsx-fundamentals` for composition and exact target URIs.

The operational instructions include `core.inquiry.INSTRUCTIONS`. Try to
disprove the explanation, compare a rebuttal to the actual claim, and check
an accessible fact that could change the answer. A withheld draft or a retry
at completion can supply a specific comparison to make. Both leave Phi free
to drop the claim or stop at a real limit. Neither asks for another post.
See [public delivery](public-etiquette.md#investigation-review).

The `report_friction` description asks Phi to record each distinct workaround
once per run, including successful detours. Routine retries need no report.
The tool is hidden in private and permissioned contexts.

Tool docstrings carry procedure; tool results carry new evidence and explicit
failure/coverage states. An overlapping run with an older PDS library revision
receives refreshed library context and must reconsider the write. The [SEMBLE] block directs Phi to PDSX record CRUD and the cosmik-records skill. Semble provides public search through query. This is local-process
coordination, not a distributed transaction across writers.

Public delivery failures return feedback to Phi for revision. The judge sees
verified contact targets, exact reply evidence, prior coverage and the complete
split-publication preview. Generated image bytes are retained for pre-publication
inspection; alt text and a blob ID do not substitute for seeing the pixels.
Public-safe verdict metadata and private report bodies remain separate.

## Inspection and caching

The [public map](context.md) shows wiring and publication time only.
Budget rendering runs on operator request. These routes require authentication.
`/api/diagnostic/context` renders a preview. `/api/context/budget` serves the last
budget snapshot; recounting is separate. `/api/cache` reports provider accounting.
Actual historical requests and tool results are in Logfire; use the operator
`hone-prompts` skill to capture the producing turn, including skills loaded later.

`model_cache_settings` selects provider-native behavior. Anthropic uses 1-hour
instruction/tool and 5-minute message caching; OpenAI uses its stable prompt-cache
key. `CacheObservingModel` records actual provider counts. A model/provider switch
does not transfer cached prefixes. Deferral can change the client-side tool list.

With `VOICE_RESET=true`, normal runs and diagnostic composition stop before
instruction callbacks and tool connections. Polling stays paused across restarts;
external triggers/resume are refused. No normal identity or memory context is
assembled behind the reset.

The external `network-activity` pass supplies `[NETWORK ACTIVITY]` in its immediate
prompt, with public stream measurements, relay checks and source links. This is
an observation with an unknown cause; it is separate from `[ALERT WATCH]` and
its operational escalation doctrine. Event material also seeds episodic recall.

## Soundings

Each private session uses the configured model and live personality, identity
and self record. Study can read public Semble notes, Next metadata, Open Music
Theory and pinned Digital Audio Claudespace scores as untrusted references.
The idea session receives the music notebook without a brief or review history.
Composition adds an instrument reference, the chosen source, five recent
listener reviews (latest per take) and five timed or whole-track notes. It may decline.
There is no required musical structure, revision count or comparison.

The article session receives identity, public release metadata, prior titles,
the chosen score and an optional alternative. No notebook or listener history.
The host validates and reviews its structured output before a create-only write.

The private audit tool measures stereo renders and the decoded WAV preview.
The prompt distinguishes measurable faults from listening judgments.
The instrument reference describes optional fade and filter controls.

Study, idea and composing sessions identify a current operator practice
goal separately from authored pages. Study can read selected sections of
Miller Puckette's textbook and measure individual sounds without publishing.

The music-revisions skill distinguishes private take ancestry from changes
to an existing public track. The composer sees the same distinction in its
instrument reference. Neither grants a write capability.
The revision skill describes the operator-only paired release command.

The Soundings research agent uses public identity and an optional public
topic. Only web_search and read_web_page are offered. Search snippets are
leads. Reading an interview is not hearing a record.

## Private inbox triage

The separate tool-free noti classifier distinguishes active product blockers,
other urgent requests and routine updates. A direct firsthand report that a
core task is blocked merits a private ping even without an explicit request.
The normal policy judge checks the proposed message before delivery.
