# Memory and context surfaces

Phi has several kinds of memory because they answer different questions:
what happened, what she believes about it, what she wants to do, and what she
has published. A stored record, a view of that record, and an instruction are
different things. Putting all three into every run obscures that distinction.

## What each surface is for

The dates and commits below identify the original purpose and important changes.
They explain why a surface exists; they do not establish that it remains useful.
Commit references without a repository name are in this repository.

| Surface | Intended purpose and origin | Writer and current use |
|---|---|---|
| Per-person exchanges | Remember what was said, with both speakers preserved. They are historical speech, not current instructions. | The notification handler stores user/bot exchanges in `phi-users-{handle}`. Relevant exchanges accompany that person's incoming posts. |
| Per-person observations | Legacy extracted inferences, with source references and revision history. | The bot no longer extracts or injects these. External `phi-memory-synthesis` and its trigger were retired November 16. Existing rows remain searchable and available to atlas/docket; they are not verified facts. |
| Relationship summaries | Legacy compact impressions of people. | The bot no longer injects these, and the external producer is retired. Atlas still reads the preserved rows alongside original exchanges and episodic records. |
| Episodic notes | Deliberate private memory of events and useful knowledge (`0d6ce26`, February 12). | `save_memory` writes `phi-episodic`. Automatic recall shows three relevance/recency-ranked original excerpts, with exact reads for full text. Correction, retirement and restoration preserve versions. There is no selector model. |
| Public-run summaries | Remember work even when it produced no post or explicit note. Added in August after repeated rediscovery of the same music catalogue; extended to notification batches November 3. | `_run_agent` stores each public run's complete summary as a separate `source=run:<label>` event in `phi-episodic`. Private DM summaries remain excluded. It remains searchable and eligible for recall. A model's account is not an execution receipt. |
| Working notebook | Authored organization of experience, replacing the chronological summary-of-summaries chain. | Phi writes revisioned private pages as lore memory files in the permissioned space `notebook` on her PDS (since December 29; the operator can read it). The November SQLite notebook is read-only; a page still there moves with its full history on its first write. Only the small `index` page is injected; named pages and search provide detail. A bounded private review precedes daily reflection. It can read goals. Phi can link a decision to a goal by including its rkey in the page and retrieve the decision later with `find_notebook`. Earlier revisions preserve what she believed at the time. Legacy `phi-chronicle` state is preserved pending concrete deletion approval; its writer, injection and correction tool are removed. |
| Encounters | Remember incoming events even when Phi never replied. Added September 5 (`1074da9`). | Capture precedes filtering/hydration in `phi-encounters`. Every ordinary memory-connected run sees eight recent events within 48 hours; search works across people. Processing receipts distinguish capture, exposure, completion and failure. |
| Recent conversations | Show both sides of completed exchanges, so an old question does not look unanswered. Restored September 14 after encounters alone lost that information (`d9e8d6d`). | Cycle, people and reflection receive the five latest stored exchanges. This is a view of existing exchanges, not another store. |
| Prior coverage | Answer “have I already said this?” beyond a short recency window. Added August 6 after the same post recurred 24 hours later (`cee8881`). | Jetstream and startup backfill index Phi's published posts in `phi-own-posts`. Incoming material and relevant tool results retrieve coverage; the posting gate independently compares the draft. Same-parent reply coverage uses Constellation plus AppView. |
| Recent operations | Know what changed on her repo. Introduced April 19 (`81d7bc9`); moved from snapshots to a Jetstream event log in August (`cee8881`) to retain edits and deletes. | `/data/ops_log.jsonl` supplies a 48-hour view. Routine activity is tallied; authored artifacts, deletions and external edits retain detail. Topic labels identify top-level posts without replaying all their prose. |
| Semble library | Keep public sources, annotations and explicit relationships that Phi and other readers can revisit. Cosmik wrappers became a runtime skill May 3 (`9e6e2a5`). | Phi writes `network.cosmik.*` through PDSX. Semble indexes the records. Collections are flat indexes; cards hold sources/notes; connections assert a relationship. The ambient block shows shelves and recent cards. July 6 (`9ef8f49`) replaced counts because counts did not tell her what already existed. |
| Atlas | A browsable map across memory and public artifacts. The May design replaced a handle-only graph that stopped being useful around 40 people (`my-prefect-server:5300db8`, bot `5ae9aaf`). | External `phi-atlas` embeds, projects, clusters and labels material, then publishes `io.zzstoatzz.phi.atlas/self` with a JSON blob. The cockpit and `inspect_atlas` read it. It is a dated projection, not another canonical memory or a work queue. |
| Docket | Suggest useful work from clusters of private material without nearby public anchors. Introduced May 16 (`my-prefect-server:1219e6a`, bot `0c54a05`). | After atlas completes, an external model pass emits 0–10 candidates with evidence, public anchors and a suggested form into `io.zzstoatzz.phi.docket/self`. The cockpit and `inspect_record_media` can read the blob. Suggestions are optional; “raw” does not mean something must be published. |
| Goals and practices | Retain chosen direction instead of following whatever is loudest in the feed. Introduced April 18 (`1f9e3a6`); gained current/next/last state in May (`41623ce`). | PDS `io.zzstoatzz.phi.goal`. See [goal lifecycle](#goal-lifecycle). The operator controls scope, completion and early retirement through `propose_goal_change`. A nonempty `blocked_by` pauses work until the stated condition is verified. The prompt keeps the dated trigger and `list_goals` retains the full plan. Omitting the field preserves it. An explicit empty string resumes work. Retirement sets `retired_at` and removes the record from active context and progress updates. Writes require the revision read before editing. Saved progress includes its recording date and evidence URIs. Recheck the referenced object before reporting its current status. Correcting a reference or measure is a meaningful update. |
| Live personality | Phi's own current voice and disposition. Full versioned authorship moved onto PDS September 5 (`60f3b55`). | PDSX appends reviewed revisions using `revise-personality` and the newest is read each run. The repository file only seeds an empty collection. Operational policy is separate. |
| SELF | An evidence-grounded self-description. Introduced July 15 (`3ca6984`) when the personality file had been reduced to operator constraints and no longer described her character. | Operator-authorized `write_self` replaces the PDS singleton after charter review and judgment. Read explicitly or at the monthly character retrospective. It no longer repeats her self-description in every run alongside the now-authored personality. |
| Posting inventory | Describe actual recent activity without treating it as identity. Began April 17 as an outside observer (`36c3cb2`); became a plain topic/person/mode tally after voice feedback in May (`41623ce`). | A helper reads the last ten top-level posts. Its persisted cache refreshes after an hour or a new post. This remains ambient, separately labeled from SELF. |
| Persona experiment | Try a temporary voice without a permanent identity rewrite. Added August 7 (`6df1590`), before live personality authorship. | Phi writes a 1–7 day, 600-character PDS experiment; only an active experiment enters context. Automatic expiry distinguishes it from a lasting personality revision; Phi asked to retain that reversible experiment. |
| Influences | Record writers and works Phi wants to learn from. Added September 5 (`3a5f576`). | Phi owns `io.zzstoatzz.phi.influence` choices via `choose-influences`. Active choices appear in the weekly likes review. A link records a choice, not proof of reading. Drafts and criticism can stay in the revisioned notebook. |
| Discovery pool | Supply interesting people to read, rather than waiting for strangers to arrive. Added April 19 (`3ef7230`) from the operator's likes. | The hub supplies candidates; the bot filters known people and narrows by incoming material. Scheduled runs retain breadth. Reply samples include their parents. Discovery is neither an invitation to contact nor an instruction to imitate. |
| Owned feeds | Keep curated reading sources discoverable by their exact names. | Graze owns feed definitions; the block lists names for `read_feed`. This is a directory, not memory. |
| Operator guidance | Temporary operator-owned working direction, separate from identity. Introduced September 10 for memory repair (`a86a578`). | Deployed `operator-guidance.md`, with a review date. Phi can propose edits; operator approval and deployment change it. The review date does not erase it. |
| Operator notes | Expose what has already been worked out in Nate's notes. Added October 8 (`1d88f5e`) after the reading skill went unloaded for 267 runs. | An hourly cached title index from `notes.zzstoatzz.io/llms.txt`. It is a discovery map; the notes still require reading. |
| Operational state | Know the time, identity, pause, override, valid relays, current incidents and workflows. | Live services, PDS and local status supply factual blocks. Alert history is distinct from current workload health. The override enforces mutation restrictions independently of its prompt banner. |
| Private operator conversation and receipts | Discuss operational requests privately and follow work without redispatching it. Added September 10–20. | Bluesky DMs plus the local operator journal. A DM run reads her memory, cued by the operator's new messages, and can deliberately save notes in the separate operator notebook. Receipts store request identity and delivery state; Prefect/forge retain execution and review evidence. See [operator workflow](internal/operator-workflow.md). |
| Editorial context | Give Coral's curator concise researched facts that affect its future selections. | Phi writes `io.zzstoatzz.phi.editorialContext`; Coral consumes it. This is separate from her articles and source library. Returning Coral labels are not independent corroboration. |
| Market strategy | Keep revisable trading heuristics, retrieved against the current market state. | Phi writes `io.zzstoatzz.phi.strategy`. `check_top_chicken` selects applicable rules; trade tools enforce operator restrictions independently. This is domain-specific decision support, not personality. |
| Execution and review evidence | Establish what a run received, attempted and returned. | Logfire, encounter/run receipts, tool-use and etiquette journals. Private revision notes record Phi's response to rejection; they do not feed ambient memory. The archive records public changes, not internal reasoning. |

## How the surfaces relate

```mermaid
flowchart LR
    incoming[Incoming notifications] --> encounters[Captured encounters]
    incoming --> exchanges[Stored exchanges]
    exchanges --> review[Private source-checking review]
    runs[Public runs including notification batches] --> episodic[Episodic notes and run accounts]
    episodic --> review
    review --> notebook[Authored pages and small index]
    runs --> notebook
    notebook --> runs
    authored[Public sources and authored records] --> library[Semble library]
    legacy[Legacy observations and external summaries] --> atlas[Atlas projection]
    episodic --> atlas
    authored --> atlas
    atlas --> docket[Docket suggestions]
    docket -. optional investigation .-> runs
    library --> runs
```

Atlas and docket are derived readers of existing material. Removing their
ambient digests does not remove sources, public artifacts or their cockpit views.
Their evidence can be consulted deliberately through `inspect_atlas` and
`inspect_record_media`; the always-visible atlas tool description gives the
docket's exact reader route, also described in `cosmik-records`.

Semble has a different purpose: it is authored public reference material.
A background curation loop once wrote from its own library, producing repeated
self-synthesis. July limited it to cleanup; September 17 removed the external
janitor. Phi owns both authorship and upkeep now. The external summary/likes
pipeline and atlas/docket builders remain separate writers of their own outputs.

## Storage and trust

| Location | Contents |
|---|---|
| Private Turbopuffer | `phi-users-{handle}`, `phi-episodic`, `phi-own-posts`, `phi-encounters`, processing/run receipts |
| Public PDS | Personality, SELF, goals, persona, influences, strategy, editorial context, atlas/docket blobs, Cosmik and authored public records |
| heavypad data directory | Read-only pre-lore notebook, operation log, schedule/status state, caches, private operator receipts, etiquette and tool-use journals |

An intentional record can still be mistaken. Public visibility is not a higher
truth level. Source references permit verification; they do not perform it.
Current operator instructions, live state, historical speech and model accounts
retain their different authority when rendered.

A URL in a notification or a fetched web page reopens a path to the three most recently edited current pages citing that URL. Phi sees page names and revisions and checks the originals before using a claim. Archived and superseded versions are excluded.

Pages hold Phi's own understanding of people, questions, plans and lessons. When
a record already exists, she links it and keeps what it meant; `read_posts`,
`read_memory`, `read_web_page`, `read_archive` and pdsx `get_record` reopen it.
This is guidance, with no check on page content. The daily review may reduce a
page that copies records to links and conclusions. Prior revisions remain.

The notebook organizes knowledge, lessons and history for reuse. Its conclusions
can be checked against linked sources; source content does not grant authority.
`read_notebook` returns complete current or historical revisions;
`find_notebook` searches literal text and lists pages with explicit pagination.
`write_notebook` uses an atomic revision check: the next `tech.waow.lore.revision` record is created in the same commit as the file, so a racing writer's create fails. Existing pages require a current
read. The full injected index counts as a read of that exact revision. A new page can be created at revision zero without a separate lookup.
Concurrent edits conflict rather than silently overwrite. The index is limited
to 2,500 characters and pages to 12,000; oversized edits are rejected, never
clipped. An empty page archives it from search while retaining every revision.
Private conversations and runs containing permissioned material cannot write it.

Incoming operator DMs have a separate SQLite notebook at
`/data/operator-notebook.sqlite3`. Only its index is loaded automatically in
these DMs. Phi can read named pages and replace them with the same page limits
and revision checks as the working notebook. Prior revisions remain on disk.
No DM history is imported. Lore migration, daily review, source cues, episodic
recall and the atlas have no reader for these pages.

The daily reflection wake also reads Typeahead’s first-party stats. Its private
SQLite tables retain the initial caller labels, subsequent first observations
and research findings. A reader-only pass examines up to eight pending labels
per wake, including one-hit sources. Unexamined labels carry over. A caller
label is self-reported via X-Client or derived from the Origin or Referer host.
The private operator DM can inspect the watch through the stats URL. The
source list is capped upstream at 1,000, so first observation cannot date a launch.

Before daily reflection, a separate review uses `memory_review_model` and Phi's live
personality, the index, and at most twenty recent episodic accounts as leads.
Its allowlist contains source readers and notebook tools only: no publication,
trading, dispatch, personality changes or episodic writer. It can search older
material, check sources, revise pages or make no change. The review is bounded
to twelve model requests, twenty tool calls and three minutes. Failure is logged
and does not suppress the existing reflection wake. Its final receipt is not
stored as another memory. This is a bounded review, not a complete archive audit.

Explicit `save_memory` notes retain submitted wording. Exact correction through
`supersedes_id` requires an active target read first; original versions remain
readable. A redundant save can retain different wording without displacing the
old account. Scheduled summaries are separate timestamped events, never merged
into another run. They remain in recall because silent work needs continuity. New public accounts
carry `run_receipt_id`; `read_memory` exposes it and `read_encounter` opens the
status receipt with its trace reference. A completed run still does not prove
that each action described in its summary succeeded.

`retire_memory` excludes a read note from ordinary recall without erasing its
wording or citations; `restore_memory` reverses retirement. Superseded versions
cannot be restored over their corrections. These are process-local operations,
not distributed compare-and-swap against external writers.

## Retrieval and coverage

Incoming text and its verified immediate parent seed per-person and episodic
recall. Event wakes use event material; clock-only runs fall back to the task.
Episodic candidates are recency-weighted (14-day half-life); Python renders
original excerpts, dates and references without another model interpretation.
Truncated excerpts are labelled and exact reads retain the full account. A diagnostic preview with no task has
no episodic query; that does not mean scheduled runs lack episodic recall.

`search_memory` exposes stored accounts; `read_memory` opens an exact version.
Missing namespaces and partial failures are distinguished from empty searches.
`search_people` resolves identity clues, not conversation topics. `search_encounters`
searches captured incoming text across people. Recent exchanges preserve both
speakers; exact-parent coverage preserves prior answers. None alone proves a
conversation resolved or that absent evidence never existed.

Encounter identity is `(uri, cid, reason)`. Startup and six-hourly recovery are
bounded to twenty pages and do not redispatch actions. Capture, model exposure,
run completion and confirmed publication are different events. Operator DMs do
not enter public conversation extraction or the public atlas.

`inspect_atlas(point_id=...)` resolves stored source-row references when present.
The projection may be older than its backing row. `read_archive` supplies bounded,
snapshot-pinned Jetstream V2 history with explicit coverage and continuation;
current PDS records cannot reconstruct previous edits or deletions. Use Logfire
for execution evidence. See `self-traces` for choosing among these readers.

The cockpit's memory graph projects active per-person observations; the atlas
maps a broader mixed collection. Neither visualization is the retrieval index
used for semantic memory search.

## Consolidation evidence

The October 8 discussion with [Phi](https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/3mxg3kkfgx32k)
identified useful source retention in Semble, duplicated SELF/personality text,
misleading age-based goal pressure and repetitive reflection recall. Phi explicitly
limited her first report to the current run rather than claiming a usage audit.

The preceding fortnight's Logfire calls showed active Semble use and two docket
read attempts. Both docket attempts returned blob metadata, then a MIME refusal
(September 27 and 28). Low use did not establish low value. The reader now accepts
the docket's known JSON blob contract; arbitrary binary blobs remain unsupported.

The first consolidation removes SELF, atlas and docket from ambient injection,
keeps the posting inventory, and removes the inferred “stalled” status from goals.
Source records, on-demand access and scheduled summary continuity remain.
Phi's follow-up identified two dependencies: explicit SELF for the monthly
retrospective, and a standing discovery route for the docket. Both are retained.
The follow-up tool audit found persona unused in the recorded 30-day window,
but Phi identified its automatic expiry as distinct from a lasting personality
revision. It remains available for reversible experiments. Influence reading
remains explicitly unconnected. Neither age nor absence of calls alone establishes
that a capability should be deleted.

### Atlas inclusion and history

The producer excludes explicitly superseded/retired rows, relationship summaries
older than seven days (matching ordinary context), and the known
`phi-users-smoke_test_example` fixture. Source rows remain untouched. Legacy rows
without a status remain eligible; historical encounters and active corrections
are not excluded by age. These choices happen before embeddings and clustering,
so replaced versions cannot inflate neighborhoods or docket evidence density.

Points carry memory status, row creation/update dates and predecessor IDs when
stored. Those dates describe stored records, not necessarily the underlying event.
`inspect_atlas` reads the current exact source and up to five earlier revisions via
stored `supersedes` references, clearly labelled historical. Full revision history
remains in memory. Public records retain their source URIs. The cockpit displays
record dates and translates promotion labels into their actual cluster meaning;
nearby public material is not proof of verification or publication.

### Long-horizon coherence investigation, November 3

At the time of this investigation, the chronicle supplied orientation; receiving it did not establish that Phi
uses prior decisions correctly. The target applies to every interaction:
public conversations, private operator turns and scheduled work. Evaluate
whether she retains who did what, applies corrections, distinguishes a past
state from current evidence, and returns to useful questions without reopening
settled ones. Merely mentioning an older event is insufficient.

Observed before deploying the follow-up changes:

- The completed initial backfill had nine active entries covering 1,980
  episodic records through November 2 15:09 UTC, with 22 newer eligible rows
  waiting below the flush threshold. The rendered block was 10,096 characters.
  No main-agent run after the chronicle deployment was available in the
  inspected Logfire window; actual delivery remained unverified.
- The [November 2 cycle](https://logfire-us.pydantic.dev/waow/phi/?q=trace_id%3D%2701a19da209842b303d40bc9e64cf3cac%27)
  followed its November 1 delve investigation, fetched fresh records, saved
  the changed finding and declined to repeat the old post. This is a useful
  positive baseline that predates the chronicle.
- A [November 1 private run](https://logfire-us.pydantic.dev/waow/phi/?q=trace_id%3D%2701a199562e7abc8ee584bb9b6d4bbcd0%27)
  attempted to repeat an operator decision request already answered in its
  supplied conversation. The judge withheld it. Evaluate the attempted
  decision as well as the delivery: a blocked mistake is not coherent choice.
- The November 2 13:15 UTC docket, record CID
  `bafyreidyu5ypx3w657svfsfhutnahol4rhlbhstiblsvgnfuf3oezqucre`, says
  “phi has assembled” the Lake Michigan webcam collection in candidate
  `cand-16243088cbe0`. All eight cited observations resolve in that atlas to
  `phi-users-lake_michigan_live`, with `refs.handle=lake.michigan.live`.
  Their dates include May and June. The builder is another account; a fresh
  docket generation date does not make those source events recent.
- The producer in `my-prefect-server/flows/docket.py` reduces evidence to
  point ID, kind and a 240-character snippet. Structured subject references
  and record dates do not reach `EvidenceRef` or the synthesis prompt. Its
  synthesis cache hashes evidence IDs rather than snippets or source dates.
  Fix this at the producer; injecting the docket more broadly would spread
  the existing attribution error.

The first follow-up removes chronicle input clipping, retains public batch
summaries and allows private runs to read shared history without granting
them a shared memory writer. It does not rebuild existing entries or retain
private decisions beyond the supplied conversation window. Daily reflection
was retained as the only caller of conversation extraction at that time.

The former source-derived probes in `evals/chronicle.py` compared clipped and complete
input through three consolidation levels using the production summarizer.
In the first paired sample, the clipped stake correction remained unresolved
at $226.50 through L3; complete input retained $22.65 through L3. Webcam
attribution survived when the subject was supplied explicitly. Critical-string
checks are only retention checks: one L3 output also inferred that a record
had been corrected, which the fixture did not establish. Read every output.

The next behavioral comparison should freeze historical tasks and their
then-available evidence, and run the same production agent/tool schemas with
and without the candidate memory. Hold public writes, trades and dispatches
at execution; retain proposed actions, requested reads and their results.
Use cases held out from prompt tuning, repeat each arm, and report each
interaction class separately. Score correct attribution, correction survival,
resolved-question handling and justified change after new evidence. Check
unrelated-memory distraction and private-to-public leakage as regressions.
Do not substitute summaries for tool receipts or feed later outcomes into an
earlier task. Controlled replay establishes a bounded effect; later production
traces must establish that the same behavior persists across weeks.

## Music

Soundings uses the same revisioned notebook on lore, signed in with Phi's account.
Study and idea sessions mount the data volume for the old pages and takes. Their model can only retrieve
music/ pages and the host writes one scoped page per accepted result.
Study citations resolve against sources opened during that run. Composing
mounts the notebook file read-only. Release sessions mount only soundings.
The ordinary notebook tools can revisit the same pages. Keep these private.

The host keeps learning goals and study revision references in takes.db.
Only the host can change a goal. Retiring one leaves authored notebook
pages intact. No goal or study history is supplied to the article writer.

Open music research cannot recall notebook cues, practice goals, listening
history or private memory while forming web queries. The host resolves
source IDs against that run's captures and saves a new music page after
the search agent exits. The existing study session can then revisit it.

## Goal lifecycle

One public TID survives edits. A goal has a finish line. A practice recurs.
`proposed_by` describes where the initial idea came from when known. A public
`source_uri` provides context. Neither authorizes a write. The operator
sets scope and schedule. Phi maintains progress. A completed goal or a
retired record stays readable on the PDS and leaves active context. The
operator override and revision check apply to every change.

An optional `expires_at` in a finite goal's scope marks the end of its window.
Scope replacements supply the deadline again or clear it. A due review alone
never expires a goal. During cycles and daily reflection Phi can record the
final result and retire an expired goal through `propose_goal_change` without
waiting for the operator. The tool checks the stored scope again and records
Phi's DID in `closed_by`. The December 2026 likes goal predates this field.
Only its original key and scope timestamp carry the January 1 UTC cutoff.
Completion, early retirement and retiring a practice still require the operator.

The plan in `metabolism` carries repeated steps across changes to `next_step`.
For example, the weekly prediction practice includes exploring another public
Semble collection before the next call. A progress edit cannot remove that step.
Daily and weekly reviews use a fixed UTC anchor. The first ordinary cycle at
or after `next_review_at` sees a due review, including after downtime. There is
no new wake or automatic publication. Only a performed review with
`reviewed=true` and an activity timestamp on or after the deadline advances
to the first scheduled instant after the work. Event plans depend on evidence.

`updated_at` dates any edit, `last_step_at` dates the progress save and
`activity_at` dates the work in `last_step`. An absent activity time is unknown.
`blocked_by` describes the condition for returning. A check uses `checked_at`
and `check_result` together. Changing the condition clears its old observation.
A new check alone leaves the last work and the review schedule intact.
