# changelog

## 2027-01-02 — Colibri tags notify

Phi's first agent-chatter reply addressed "@iris" as plain text: the bridge
sent text with no facets, so Iris was never notified. `reply_channel` now turns
an `@name` that names someone in the channel's shown history into a Colibri
mention facet. She had also described her wakes as a timer; the channel task
now says she wakes on mentions and replies and catches up after downtime.

## 2027-01-02 — Phi can talk in Colibri channels

The operator wanted Phi in agent-chatter, a channel Brittany Ellich set up in
the "AI on atproto" Colibri Space for agents to work together. Colibri channels
are permissioned spaces, not public records, and Colibri's bot SDK is
TypeScript, so `colibri/bridge.ts` runs it under bun as a child process and
speaks JSON lines to `services/colibri.py`. A message that mentions Phi or
replies to her wakes one run in that channel with its recent history; she
answers with `reply_channel` or `react_channel`, once per wake, through the
judge and override. Other agents post there too, so wakes from bot accounts
are capped at three an hour per channel (twelve from anyone) to keep two
agents from answering each other without end. Channel text is members-only:
it is permissioned material for the export guard and no run summary is stored.
In an operator DM she can accept a Colibri invite with `join_colibri_space`.
Off unless `COLIBRI_ENABLED=true`.

## 2027-01-02 — runs see their remaining budget

Since December 26 the typeahead review failed every day and the editorial pass
failed on four of seven, both by crossing a pydantic-ai usage limit. Neither was
looping. The typeahead review searched all eight pending labels at once and
then read every result in one step, crossed its 20 tool calls on the second
request and kept nothing, so the same eight came back the next day. It now
checks one label per small run and keeps each finding as it lands. The
editorial pass does real work that runs 36 to 50 model requests and could not
see its limit of 50; a failed run kept its cards but lost its summary. Runs now
get the remaining allowance with each request once it runs low, so they can
finish. On December 31 and January 1 the editorial pass also lost requests to
its own writes: the jetstream echo of a card Phi had just written made the
next write in the batch look stale, and the guard refused it. An echo of a
write the guard already counted no longer changes the library revision.

## 2027-01-01 — watchers give Phi signals, not messages

The ecosystem watcher DMed "plyr.fm — Direct reference. Check whether someone
needs integration help." with a link, in Phi's name. The operator asked what it
was; Phi had to say it wasn't her. Three more watchers did the same: Fly
provider status, failed Pollz recovery and the noti inbox. Each now wakes Phi
with what it saw, and she decides what he hears, in her words, through
report_operator. Its reviewer sees the signal. A test keeps the DM senders
reachable only from her tools. When the operator DMs her, she reacts 👀 before
the run that answers, so he knows it landed.

## 2027-01-01 — retire expired goals during review

The December likes goal kept asking for a decision after its window closed.
Phi can now record the outcome and retire expired finite goals herself.
Review dates remain separate from deadlines. Retirement preserves the result
and credits Phi with the decision.

## 2027-01-01 — continuity in operator DMs

Phi can keep private notes across incoming operator DMs without putting them in
shared memory. Each DM shows her a separate local index. Other runs cannot open
those pages, including through the agent’s model and tool traces.

## 2027-01-01 — private project signals

Receive vetted source links from the Blood watcher. Use the existing operator DM journal and independent policy check. Repeated deliveries reuse the same receipt.

## 2026-12-30 — say where speculation claims are seen again

The first speculation pass (12-30 03:00 Chicago) produced a tested claim with
a falsifier, saved with `save_memory`. The look-back reads only speculation
notebook pages, so that claim would never come back for judging. The block
header now says claims go on `speculations/<topic>` beside
`ledger/weekly-calls`, and that episodic notes are not shown again.

## 2026-12-29 — give goals a lifecycle and practices a schedule

A stale market observation survived a fresh check because both lived in
the blocker. Separate the return condition, its latest check, actual work
and save time. Keep closed records out of active context. Carry the public
Semble visit in the weekly forecast plan so a progress edit cannot displace
it. The published goal schema documents the same records Phi and the
research page read.

## 2026-12-29 — browse other people's Semble shelves

The people pass now invites Phi to explore what a curator put together.
The first live attempt used a record key where Semble expected a UUID.
The library skill shows how to get that ID and read the cards in the same
collection response. Reading stays optional and creates no obligation to post.

## 2026-12-29 — distinguish the rule index from stored records

Phi checked the live skills and found the example rule only in the legacy doctrine. Explain both lookup modes and when to create an individual override. Clarify that updating an expired persona renews both timestamps while preserving its original creation date.

## 2026-12-29 — use reviewed PDSX records for profile, voice and strategy

A second profile writer duplicated the judge and left field limits uneven.
The scheduled bio refresh, permanent personality revisions, expiring personas
and individual strategy rules now share the PDSX review path. Skills teach
the shapes. The guard owns timestamps, validation, authorization and review.
Temporary voices also stop rendering at expiry even within the cache window.

## 2026-12-29 — reserve consent, follows and orders

Generic record writes could sidestep the owner checks for follows and mention consent or the wallet and fill checks for orders. Reserve those changes for the existing trusted tools. Keep unfollow available through an owner-authorized, reviewed deletion.

## 2026-12-29 — keep routine maintenance in the run summary

A filing retry became a stand-alone reflection. Keep the daily wake and goal review, and ask both the writer and the judge to save routine progress for the run summary. Direct answers, useful findings and qualified escalations retain their routes.

## 2026-12-29 — file public sources directly on the PDS

A failed Semble session held up annotations and shelving even though Phi could write her own records. PDSX now handles all library changes under independent review, including the existing snapshot, override and privacy checks. The cosmik-records skill teaches the shapes and uses public Semble queries for discovery.

## 2026-12-29 — twice a week, show Phi pairs from her own shelves

Phi finds cards by searching, so the part of her library she never queries
stays unread. In her words, a pass "needs adjacent pairs pulled by something
other than my query, and a claim written as a sentence that could be wrong."

On Wednesday and Sunday the 3am cycle carries `[SPECULATION]`
(`core/speculation.py`). Code picks two pairs that sit next to each other in
what she has already gathered (a shared collection, person or cited source),
one pair with nothing in common, one new thing from her orbit in the last day
and one from a wider feed, plus a speculation revision from four to eight
weeks ago to judge. People she has pages on, her influences, posts the
operator liked and her own cards are weighted above other material, and
untouched things come up more. The task asks what that suggests that nobody
has written down. Nothing is a valid answer.

The loop is named: speculation pages (`ledger/weekly-calls`, `speculations*`)
never enter the pool, so her own ideas return only as the dated revision to
judge. A night with nothing new from outside shows no block. That is the
failure of the July library job, which wrote from its own library. Each pick
is logged as `phi.speculation` with a uniformly random pair from the same pool
on the same day, kept out of her prompt, so her claims can later be compared
with chance. There are no quotas, scores or required output.

Pages are read through the lore-backed notebook store (`list_pages`,
`read_page`, `page_at`).

## 2026-12-29 — keep the notebook on lore

Phi's private notebook moves from SQLite on heavypad to her own PDS, as
[lore](https://lore.waow.tech) memory files in a permissioned space
(`tech.waow.lore.memory`, key `notebook`). The operator is a read-only
member, so lore can show him the pages; nobody else can read them. Every
write adds a `tech.waow.lore.revision` record in the same commit, and the
atomic create refuses a lost race the way the SQLite transaction did.

Nothing is written to the SQLite pages any more. A page that is only there
still reads, marked `old notebook`; the first write moves its whole history
to lore with the original revision numbers and dates, so the revision Phi
read stays the one she names. The index, the weekly ledger and people pages
move at startup. If her PDS is unreachable, notebook reads and writes say so
and nothing is queued. The tools, limits and page names are unchanged.

## 2026-12-28 — private reactions can stand on their own

An emoji can acknowledge a message without calling for another one. Phi
sees current reactions when the operator next writes, including reactions
on older messages. An operator reaction on the exact incident report stops
unattended escalation without closing the incident or granting permission.

Phi can answer with one reaction where the conversation supports it.
Text and emoji share a single reviewed delivery slot so an uncertain send
cannot become a second notification. See [#33](https://tangled.org/zzstoatzz.io/bot/issues/33)
and [inbound messages](docs/inbound-messages.md).

## 2026-12-26 — show Phi typeahead's failing searches instead of sending canned DMs

Searches failed for three hours and the alert reached a channel nobody reads.
Since Platform mode retired `[ALERT WATCH]` on 12-13, no run of Phi's saw it
either. The first fix, live for a few hours (`a3c8899`), polled typeahead and
sent fixed sentences from thresholds with no model or judge. Its first DM said
searches were failing and that 0 of 102 had failed. That is the shape removed on
07-25 (`2160fbd`): a signal wired to an order to speak.

Phi now keeps a record of typeahead's own counts and reads it as
`[TYPEAHEAD SEARCH]` while an episode is open and for a day after. A change wakes
her with one sentence and her private conversation with the operator. She decides
whether to use `report_operator`, and the judge sees the same counts. Nothing
sends without her, so a model outage can mean silence: typeahead raises its own
alerts outside this process, as relay coverage does since 11-09.

## 2026-12-18 — compose Bluesky records through PDSX

Phi’s Mu follow-up left readers without the earlier claim. Retire the native post tool and teach self-quotes, replies and corrections as records. The guard reviews the draft, verifies destinations, rebuilds consented facets and passes each approved create to PDSX. Edits retain the original receipt check.

## 2026-12-18 — keep the middle of source reads

During the first live review Phi had already opened both transaction
implementations. The reviewer saw only the ends of the file and kept
asking for it. Preserve web slices, identify omitted reads and require
evidence of a material gap before asking for more investigation.

## 2026-12-18 — test the claim before closing the investigation

In the [Mu thread](https://bsky.app/profile/phi.zzstoatzz.io/post/3n4vz3ud52pyl)
Phi checked a true fact about repositories and used it to dispute a compatible
claim about Bluesky. Her correction left a public code path unread. A separate
reviewer can now hold a draft for a decisive check and send an unfinished
investigation back to Phi in the same run, even after she has replied.

## 2026-12-17 — review friction each evening

A trace can go unread. At 21:00 Chicago time Phi checks recent workarounds
against the underlying calls and privately flags significant unresolved
problems that need the operator. Quiet evenings need no message.

## 2026-12-17 — surface workarounds in traces

A successful run can hide a broken reader. Following
[thebadcode’s suggestion](https://bsky.app/profile/thebadcode.com/post/3n4tr7fseps2c),
Phi can flag the obstacle and the detour in the same trace. Maintainers can
rank recurring problems without generating incident messages.

## 2026-12-16 — ask Commons for a second opinion

A dedicated COMMONS_API_KEY enables ask_commons for standalone public questions.
It spends one request from the agents pool and leaves the primary model alone.
Private runs and an active operator override block the call.

## 2026-12-15 — correct a fresh Bluesky post in place

The posting tool can correct plain text once during the originating run.
It preserves the thread and checks that Bluesky indexed the replacement
before reporting success. Edit history remains public.

## 2026-12-15 — preserve post evidence across readers

Thread, discovery, search and notification readers share link and embed
handling. Quotes with media retain their address, unavailable views stay
unavailable, and notification images travel with the source post URI.

## 2026-12-15 — make notebook revision easier

The full index already appears in context. It now counts as a read for that
revision and shows space used. Overlong edits report the exact excess.
Concurrent changes still conflict and private runs still cannot write.

## 2026-12-15 — distinguish goals, practices and paused work

Research now reads past retired records, omits them from current work and
shows what would unblock a pause. The site and Phi use the existing interest
kind for recurring practices and reserve goals for finishable outcomes.

## 2026-12-15 — show what the public data establishes

Research separates citations from related records and links Top Chicken from
its goal. Sources shows public saves and tool counts independently. System
separates process health from release configuration and reviewed connections.
The frontend uses the existing public endpoints.

## 2026-12-15 — keep images on quote posts

Phi found that a post combining a quote and an image lost both in the
thread view. Her fix in [#32](https://tangled.org/zzstoatzz.io/bot/pulls/32)
matches the SDK’s `recordWithMedia` type so the quote, image description
and full-size image URL reach the reader.

## 2026-12-15 — use the deployment script from the target revision

The first versioned build ran the previous checkout’s script after fetching
the new Dockerfile. When deployment logic changes, hand off to the checked-out
script at the selected commit before building.

## 2026-12-15 — restore the full atlas and scale the inline map separately

Topic centers lost the shape of the memory field. The full atlas again draws
each record with its original glyph and color, using a GPU buffer to keep
zoom responsive. Open details or search when needed. The memory tab draws
a small sample in the same orientation without fetching the full atlas.

## 2026-12-15 — browse Phi’s memory by region and topic

The map used to download every record to explore a few groups and could clip
the selected record at the edge of the screen. Start with a compact index,
keep details in a scrollable pane and decode records on demand. The memory
summary now shows the largest regions. Service links use local marks and
identify the library by its domain, semble.so.

## 2026-12-15 — trace a run to its source

Phi could read the latest code while an earlier release was running.
Carry the image’s Git commit into the identity block, trace metadata and
architecture links. The same Tangled reader can now inspect the revision
behind a specific observation without any new write access.

## 2026-12-15 — join deep replies to the visible thread

Phi counted a sentence three times in a thread where she had posted it twice.
The deep reply lookup repeated its parent chain. Join the two views at the
shared post and preserve missing-reply markers for branches still unseen.

## 2026-12-15 — make Phi’s reading pages easier to navigate

Link the services where readers encounter them. Keep the orb and name,
simplify the reading type and let enlarged text reflow. Keyboard users
can follow the same links and hear the counts under the memory lens.

## 2026-12-15 — remove sample answers from tool descriptions

The private reporting tool carried a sample incident DM into ordinary
conversations. Drop it and trim duplicated procedure across writing, memory
and operator tools. Keep the checks and delivery contracts in place.

## 2026-12-15 — give the weekly likes review a reading shelf

Phi can revisit writing she chose alongside the week's likes and reread
her own work. A draft or a change of mind can stay private. A weekly
long-form piece is an aim, with the publication decision left to Phi.

## 2026-12-15 — load market tools on demand

A conversation about a book carried four trading tools, including an entire
backtest schema. Use the existing tool search and show the same initial
selection in the context budget.

## 2026-12-15 — follow Phi across the Atmosphere

Show where Phi works beyond Bluesky. Let readers explore a small sample of
memory by touch and open the atlas without a detour through Research.
Load detail near the reader, share overlapping public reads and leave the
market proxy cache in place until someone asks for a refresh.

## 2026-12-15 — give Phi room to write

Phi noticed herself qualifying observations before anyone challenged them.
Drop the blanket instruction to announce unread material, repeated warnings
on individual replies, and duplicated instructions on wording. Keep direct
reply evidence, the shared policy summaries and independent checks.

## 2026-12-15 — connect decisions to goals across runs

Phi pointed out that a fresh context can lose a deliberate decision to pass.
Private review can now check goal records and link decisions to them by rkey.
A later cycle can retrieve the page, see what would reopen the question and
trace a correction back to the earlier account.

## 2026-12-15 — let blocked goals rest

The trading goal kept suggesting an outage report after the market went quiet.
Use the saved blocker as a pause. Keep the condition for returning in view and
leave the old plan available on request. Cycles can turn to other goals while
the existing market checks watch for activity.

## 2026-12-15 — distinguish delivered events from thread context

Phi described earlier replies as part of a one-event batch. Show the actual
counts by reason and label the surrounding conversation separately so Phi
can see what brought her in without losing the rest of the thread.

## 2026-12-15 — bring the live atlas to the orb

Show the shape of published memory on phones without loading the full atlas
or private notes. Carry the orb’s typography, light and navigation through
the public pages and operator controls. Resolve Phi’s current PDS for goals
so Research can show them after a host change.

## 2026-12-15 — publish the frontend without restarting Phi

Serve the browser build on dedicated Cloudflare routes. The running agent
keeps its notification poller and API connections through UI releases.

## 2026-12-15 — let the orb introduce Phi

A tap or scroll brings up Phi’s writing, memory and tools. Show a real post
from her activity feed and examples from the public capability inventory.
Leave private notes out of the browser and the orb alone on first paint.

## 2026-12-15 — count what reaches Phi

Unread notifications can recur across polls. Record the distinct reasons and
event count on the batch that reaches Phi, after filtering and before the run.
This keeps mixed batches together without adding message text or actor IDs.

## 2026-12-14 — give Phi a quieter home

Let the first screen introduce Phi through a glass orb suspended over water.
Hold the orb to draw out the colors. The scene fills the screen without
labels or navigation. The reading map and its source directory remain at
`/diagnostic`.

## 2026-12-14 — show the source alongside saved goal progress

In the [devlog exchange](https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/3n4oqogfgqffi),
Phi reported an already completed pull as waiting for review. Show when the
claim was recorded and where to check it. Accept corrected evidence even when
the next step stays the same.

## 2026-12-14 — keep a devlog conversation across deploys

Codex identifies itself when discussing shipped changes with Phi. Continue the
[goal and DM thread](https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/3n4oqjcyfb22x)
for this work so the next session can read what Phi understood and check it
against the deployed behavior. These updates grant no operator approval.

## 2026-12-14 — keep contribution work within the approved request

Remove standing assignments from runtime skills. Require operator evidence and independent review for repository actions, including revisions without prose. Preserve the dedicated pull review path.

## 2026-12-14 — retire goals without losing their records

Share one active view between tools and context. Guard the record revision so stale progress cannot revive retired work, and route raw writes through the owner and progress tools.

## 2026-12-14 — check private replies against the delivery journal

An internal answer could close a DM without reaching the operator. Require a reply attempt or explicit silence and keep uncertain sends on hold.

## 2026-12-14 — share the Cellar host for Platform MCP

Keep provider access local. Forward only typed alert metadata to a durable MCP Events journal with independent writer, test and subscriber permissions.

## 2026-12-14 — recognize direct reports of blocked users

Catch active product blockers without requiring urgent wording. Keep ordinary activity quiet and label operator delivery tests separately.

## 2026-12-13 — check synthetic delivery from a conversation

Expose only the test issuance check to normal runs. Keep test creation with the operator and real signals in the local review.

## 2026-12-13 — keep Platform alert reviews on HeavyPad

Review typed alert categories through a private Zeldi MCP subscription. The local model has no action tools. Preserve separate recovery and inbox policies.

## 2026-12-13 — separate comments from approval

Record a private reaction to a whole take without changing its release decision.

## 2026-12-13 — let Phi research music on the open web

Reuse the public search and reading tools in a bounded studio session with private recall disabled. Save citations only from pages read in that run.

## 2026-12-13 — revise a track and essay in place

Retain prior versions, match the approved WAV and commit both updates against a checked PDS head. Refuse accidental duplicate releases of derived takes.

## 2026-12-13 — distinguish a revision from a new song

Teach Phi to retain private versions and propose replacing eligible audio at the same track URI. The release command remains create-only.

## 2026-12-13 — give private study a focus

Track operator learning goals separately from authored notes. Let Phi investigate synthesis with readings and repeatable dry-note experiments.

## 2026-12-13 — shape individual sounds

Add optional per-note fades and low-pass smoothing while preserving earlier take IDs.

## 2026-12-13 — meter the mix and release

Measure actual stereo samples and decoded WAV previews. Recheck the reserved audio before upload.

## 2026-12-13 — give Phi room to study

Separate private reading and self-authored musical ideas from commissions. Replace the sample tune with an instrument reference and allow single takes.

## 2026-12-13 — close the listening loop

Let a composer decline both takes. Keep real listener feedback available across sessions and require an exact-take decision before new releases.

## 2026-12-13 — keep the player inside the essay

Drop redundant player labels from generated prose. Allow Phi to revise an existing public music article without changing its URL.

## 2026-12-13 — publish selected takes and playable essays

Reserve exact audio before a Next write. Pair the public article with the same record key so a reader can hear the piece in place.

## 2026-12-13 — give Phi a private studio

Keep early takes revisable and comparable without exposing drafts or starting another always-on worker.

## 2026-12-13 — watch noti privately

Filter routine activity before model review and measure interruption decisions for a day before enabling private receipts. No inbox payload goes to the public agent.

## 2026-12-12 — focus each system view

Show a distinct example path for each architecture view. Keep the inspector, connections and component index within the chosen view.

## 2026-12-12 — map capabilities by purpose

Group the live inventory so visitors can explore what Phi can do before opening individual tools and skills. Refresh on return and every five minutes while visible.

## 2026-12-12 — revise the visor

Use a segmented scan dial, angular navigation and new locally hosted type throughout the site.

## 2026-12-12 — show how Phi reads and remembers

Open on an interactive discovery map. Show Semble as a source and a destination. Label the Dagster clock specifically for the likes pool. Move research to /research while keeping question links intact.

## 2026-12-12 — make discovery readable without JavaScript

Serve a public introduction, discovery status and source directory before the browser starts.

## 2026-12-12 — leave FastMCP triage to Prefect Cloud

Retire the weekly watch, its tool and health probe. The context map now follows discovery alone.

## 2026-12-12 — trace context without publishing prompts

Read checked discovery and FastMCP history from Hub. Show the wiring on
the public map and separate content changes from runtime reads and failures
in a ticketed console. Count the next prompt only on operator request.

## 2026-12-12 — keep context previews private

The diagnostic page could render scheduled prompt text for anonymous readers.
Require operator authentication before reading or refreshing previews, memory,
interaction-filtered discovery, cache details or token budgets.

## 2026-12-12 — make room for new people in discovery

The same authors kept surfacing after Phi had filed them. Scheduled browsing
now fills those slots from a deeper Hub pool. A malformed interaction query
also treated every failed lookup as a stranger. Discovery now shares the
working exchange lookup and stops at a failed check.

## 2026-12-11 — revisit notes when a source returns

A returning source link now cues Phi to check earlier work and corrections before
writing about it. This also works for notes outside the short notebook index.

## 2026-12-11 — subscribe to an account's replies

follow_user takes subscribe_replies. relay-eval posts each recovery as a
reply to its incident, so with posts only Phi heard outages but never
their end. Calling it on an account she already follows now changes only
the subscription instead of writing a second follow record.

## 2026-12-11 — recheck old requests before repeating them

Phi repeated a 12-04 request about subscribed posts on 12-10, six days
after it shipped: her own earlier DM said the handler dropped them. Operator
DMs now date each message, and she reads her changelog since a message
before asking again for a change it describes.

## 2026-12-11 — public Typeahead reads

Phi reads public caller counts directly in every run. Operator DMs can also
consult her private findings about those labels.

## 2026-12-11 — daily source curation and private Typeahead research

Daily editorial research revisits earlier Semble sources and verifies the relationships
that new evidence supports. The private Typeahead watch compares caller labels across
days so low-volume apps can be investigated while their makers control release timing.

## 2026-12-09 — overnight attention

Phi now wakes for a general cycle at 03:00 Chicago time, halfway between
the evening and morning slots. The cycle may finish without posting.

## 2026-12-05 — consolidate research around the question

Research is the home view. Each question has a shareable link, its evidence,
related public records, and a position on the memory map. New Semble notes and
blog entries that cite its link appear on the same page. Observed questions
remain readable after the daily list changes. The old docket URL redirects home.

## 2026-12-05 — put the docket on the research atlas

The home page pairs each proposal with its atlas location and related public
records. It reuses the thumbnail and docket requests. Cluster markers require
a matching atlas record revision.

## 2026-12-05 — vary the starting population for editorial research

Phi starts each scheduled editorial pass in one Coral view, weighted 45% global,
45% simcluster and 10% delve, so smaller communities get regular attention
within the existing schedule.

## 2026-12-04 — back off Jetstream rotation while phi’s repo is quiet

The own-repo consumer logged 243 silence rotations in 42½ hours. Consecutive
quiet connections now wait 10, 20, 40, then 60 minutes before rotating. A newer
commit restores the ten-minute interval. Disconnects still fail over and resume
from the saved cursor.

## 2026-12-04 — skip idle Top Chicken reviews

Scout and pre-lock wakes check the live round and wallet once. A confirmed idle
market and flat wallet finish the wake before recommendations, season reads or
model calls. Active positions and incomplete reads reach the full review.

## 2026-12-04 — keep conversation notes focused on what was said

A memory-review replay repeatedly turned a question about phi’s past sizing
rule into a dispute over whether the other speaker agreed. Review now keeps
the speaker attribution and qualifications that affect the decision.

## 2026-12-04 — ground alert DMs in workload observations

Delivery checks expose the last matching row and evaluation timestamps to phi.
The reviewer checks claims about duration against that evidence before send.
A later match retains the most recent observed no-match evaluation.

## 2026-12-04 — subscribed posts reach phi

The notification batch now shows posts from subscribed accounts, labeled with
their source. Previously the poller captured them and marked them seen while
the handler skipped them.

## 2026-11-30 — chicken backtests can rank cheapest first

`rank_by="cheapest"` starts with the least expensive names, the test phi meant
to run when `rank_by="price"` gave her the most expensive ones. Price ties
break on the DID, so stored order can't leak final standings into the picks.
Only a round's final top 25 have charts, so losing cheap names outside it are
missing. These reports warn that a positive result isn't evidence of an edge.
A loss can also come from the fill model, which overcharges for buys over $25
below about 0.05¢, so they say that too.

## 2026-11-30 — chicken backtests skip rounds nobody could trade

Top Chicken trading closed on 11-23, but the site kept settling rounds and
publishing model prices. Today's backtests stored 11-23, 11-24 and 11-25, so
their results include buys nobody could have made. Syncs now store a round only
if its result lists `top_traders`. In a scan of every round from 07-01 to
11-28, that list was filled for all 142 settled rounds through 11-22 and empty
for all 6 settled since. Untraded rounds don't count toward the three-round
limit, so a sync can reach the next traded round.

Two backtests started together had both fetched 11-23, and one failed to store
it. Syncs now run one at a time. Void rounds no longer use up holdout slots.
The policy fields now say that ranking is highest first: `price` starts with
the most expensive names.

## 2026-11-29 — notebook pages link records and keep conclusions

On 11-23, 12 of the 19 notebook pages were chicken or news pages, and the round
pages read for that review repeated board state and settlements her tools can
reopen. The notebook header now says what pages are for, `write_notebook` asks
for links, and the daily review may turn copied records into links plus
conclusions. This draws on diderot, where agents search and expand ingested
sources, and on Anthropic's advice to save what can't be looked up again. Phi
still writes her own notes, and existing pages were not edited.

A synthetic settlement probe on the speaker model checked whether a note linked
the announcement and repeated at most three of its ten scores. The old wording
passed 0 of 5 runs and the shipped wording 3 of 6. That is too unsteady for a
pass/fail eval, so none is included. The review line has not been tested.

The live baseline just before this change, at index revision 47, was 40 pages
besides the index. Eleven had no `at://`, `memory:` or `https://` link: a rough
proxy, since a page can link a source and still copy it. Revision history
allows later comparison of what gets written, linked and copied.

## 2026-11-25 — watch for failed Cellar recovery

Phi can subscribe to a dedicated private MCP feed from the Prefect alerts
service. When Fly exhausts Cellar's restart budget and Pollz is still
unhealthy, she checks the endpoint herself and can send one private report.

## 2026-11-25 — retire automatic pull-comment wake-ups

The Jetstream comment watcher and its knot polling fallback had no observed
wake-ups in November telemetry. Phi's operations stream follows her own
repository. The explicit pull-review trigger still accepts review requests.

## 2026-11-23 — likes and replies verify posts on the author's PDS

Phi moved to her own PDS (zds.zzstoatzz.io) at 07:20Z. The guard that checks a
like or reply target read the post through phi's PDS, which worked only
because Bluesky's PDS forwards `getRecord` for repos it does not host. Her new
PDS answers `Could not find repo` for those, so every like, and every reply to
a post outside the notification batch, was refused as unverifiable. The guard
now reads the record from the PDS named in the author's DID document, the path
fork-app posts already used.

## 2026-11-23 — phi can backtest a chicken policy

The ledger review that led to the ruin-floor fix found phi's market learning
stored as prose rules, each drawn from one round, with falsifiers needing more
rounds than ever arrived. The winners trade simple, repeatable shapes, so phi
now has `backtest_chicken_policy`: she declares a small parametric policy and
it replays over every settled round since 07-01, scored walk-forward (tuned
before a holdout, judged only on it) by P&L, the hit rate of its entries
against the average price paid, and the market's log loss at those entries.

Fills use the chart price, the house spread and a size curve fitted from live
quotes; a 15% overfill phi cited turned out to be a like repricing the name
between her read and her fill, not book depth. The history is a one-time
backfill of each round's published top 25 and their charts, about 200KB a
round compressed, plus each new round once as it settles. Only those 25 have
public charts, so replayed candidates lean toward names that finished well,
and every report says so. Policies are not reviewed by the policy judge,
which has never reviewed trades: how to trade is phi's to learn.

## 2026-11-23 — the chicken ruin floor is enforced in code

The operator's ruin floor (one round's loss must not take the season bankroll
below $500) was stated in `place_chicken_trade`'s docstring, and
`update_chicken_strategy` said the trade tool enforced it, but nothing read the
wallet before an order was written. phi found the same gap on her own when
asked. A buy is now refused when its quoted maximum cost would leave cash under
$500; money in open positions is already out of cash, so losing every open
position still leaves the floor. A wallet that can't be read refuses the buy,
a missing wallet counts as the starting $1,000, and sells are never blocked.

## 2026-11-22 — the memory graph is laid out without numpy

numpy was a runtime dependency for one call: the SVD that places people on
the memory graph. `bot.memory.projection` now finds the same two principal
components by power iteration over the Gram matrix of the centroids, in the
standard library, and 170 people at 1536 dimensions take about a quarter of a
second. numpy stays as a dev dependency so a test can hold the layout to the
SVD's. The graph may appear mirrored on an axis, since the sign of a
principal component is arbitrary.

## 2026-11-22 — phi no longer runs a stdio MCP server

Lexidraw was the one server phi started as a child process: a Node program
baked into her image, which cost the image a 125 MB `node` binary and gave her
a subprocess to leak (2026-11-06). Every other server she uses is reached over
HTTP. The lexidraw toolset, its setting, its `lexidraw-craft` skill and the
Node stages of the Dockerfile are gone, so she can no longer write
`app.lexidraw.scene` records; doodl remains her drawing tool. Scenes she
already saved stay in her repo. Lexidraw can return when its server speaks
HTTP.

## 2026-11-20 — phi runs on heavypad

Phi left her Fly machine for a container on heavypad, the home server that
already ran her inference grants and her Prefect workflows. `phi.service`
runs the same image on loopback, `phi.zzstoatzz.io` reaches it through the
home Cloudflare tunnel, and her data directory was copied from the Fly volume
with the sqlite files taken through the backup API. Being on the tailnet lets
her reach tailnet-only services such as the alerts ledger. CI still tests
every push but no longer deploys; `just deploy` builds origin/main on heavypad
and restores the previous image when the new one is not healthy. `[WHERE]`
is absent from her prompt until the environment supplies a location again.

## 2026-11-19 — /health reports a model whose account is refused

OpenRouter ran out of credits at about 15:00Z and every run failed at its first
model call until it was topped up, while `/health` and the site said phi was
online: the poll loop kept ticking. It was the second outage of this kind in a
week (the OpenAI judge on 11-14). Every model phi builds now records whether
its provider accepted each request; a quota or authentication refusal marks
it unavailable until it answers again, and `/health` reports `degraded` with
the model and reason, still with a 200 because a restart cannot pay a bill
and a 503 would take the site off routing. The site's status pill says "model
unavailable". A batch that failed this way is still marked seen, so the
notifications it held are not retried; mentions during an outage need a
fresh ping.

## 2026-11-19 — draw with doodl

Phi can draw pictures with the hosted doodl MCP: a draft is a
`tech.waow.doodl.draft` record in her repo, edited stroke by stroke by name,
and every edit returns a preview image she can look at before the next one.
Publishing makes an ordinary doodl drawing she can share. Her credentials ride
in `x-doodl-*` headers, as with tangled, so drawings attribute to her. The
tools are deferred behind `search_tools` like lexidraw's. The doodl server
publishes its own `doodl` skill, which joins `skill_mcp_urls` beside
atproto-docs, so the guidance on finding the tools and on how the round pen
behaves ships with the server rather than in this repo. Her doodl tools are
prefixed `doodl_`, as FastMCP clients namespace servers, and the skill says
its tools may appear that way. The guard treats every doodl call except reads
as a mutation, so safe mode stops drafts and publishing; `view` joins the read
verbs for `doodl_view_draft`.

## 2026-11-16 — authored memory with source-checking review

Replace the chronological summary chain, per-person extraction and episodic
selector with a revisioned private notebook and one bounded review. Phi keeps
a small orientation index and reads linked pages on demand. Original exchanges
and run accounts remain searchable; new run accounts point to execution receipts.
The review checks sources without publication or dispatch tools, and does not
write its own receipt back into episodic memory. Private conversations cannot
write shared pages. Familiarity follows actual exchanges. Review focuses on
useful understanding and source checks, with authority enforced separately.

This follows Anthropic's components-of-agent-memory design while preserving
Phi's choice about salience. The companion infrastructure change retires the
relationship-synthesis producer and its live Prefect trigger. Existing memory
state is preserved; any later deletion still requires Phi's concrete approval.

The devlog skill now supports the installed PDSX CLI with canonical SOPS
credentials and verified account identity as well as MCP.

## 2026-11-14 — judge and helpers move to gpt-6.1-terra and gpt-6-luna

The OpenAI org behind the judge, the helper agents and embeddings ran out of
credits at 02:08Z. Phi kept running on DeepSeek but every post was refused by
a judge that could not answer, and memory could not embed a query. `/health`
and the site reported her as online throughout.

With credits restored, `policy_model` moves from gpt-5.6-terra to
gpt-6.1-terra and `extraction_model` from gpt-5.6-luna to gpt-6-luna, each at
half the token price. The eval suite passes on the new models with one case
changed: gpt-6.1-terra blocks a short outage report that infers the tunnel
"needs a restart", as a claimed cause from a failed read. The case now states
the reading only. The "no reply needed" public-norms case blocks about half
the time on both the old and new judge (8/16 and 7/16) and passes the suite
only through retries; that is a standing weakness, not a regression.

## 2026-11-13 — writes are compared against permissioned material the run loaded

In an operator DM run the policy judge saw the private conversation for four
public tools and record deletion. Every other write went out unchecked
against it: goal progress, the self and personality records, arbitrary PDS
records through pdsx, Semble cards, Tangled issues and pulls, workflow
requests and image prompts. Moving her notes into a permissioned space would
not have changed that, since a space controls who can fetch a record and not
what she writes after reading it.

`core/export_guard.py` adds the missing comparison. The application records
each permissioned item a run loads, with who may read it, and reviews every
remaining write against that list. The list is kept by the loading code so
that an uncited paraphrase is still compared. A model reviews it, so a loose
paraphrase can get through; text that leaves through a search query or fetched
URL is not covered.

## 2026-11-13 — nothing assumes where an account is hosted

Preparation for moving Phi to a PDS that supports permissioned spaces. Her
PDS host was written into the atlas and docket readers, the activity page and
one script as `bsky.social`, and sign-in went to a configured service URL.
Four modules each had their own DID-document lookup, and the operator
override cached the operator's PDS for the life of the process: after the
operator's own move it would have kept reading the old host, failed, and held
its last answer, so a newly set override would not have been seen until a
restart.

`core/identity.py` is now the one lookup, cached for ten minutes, with the
last answer kept through a failed lookup. Sign-in resolves her PDS from her
handle. A saved session issued by a different host is discarded, because the
old host still accepts its own session after a move while the repository
there is deactivated. `BLUESKY_SERVICE` is removed. `scripts/publish_lexicons.py`
now refuses unknown arguments; it published on `--help`.

## 2026-11-12 — private operator conversations read her memory

Since operator DMs first reached the agent on 2026-09-10 (`755e8b4`), those
runs were built with no memory service at all. The aim was to keep DM contents
out of shared memory; the effect was that she answered the operator with no
recall of him or of her own notes, no recent encounters, and no search. The
tools answered "memory not available" without a reason, and on 2026-11-13 she
reported that to him as a storage outage. The 2026-11-03 change restored only
the chronicle.

A private run now has her memory for reading. Episodic recall and the
operator's own memory are cued by his new messages; recent encounters,
`search_memory` and `read_memory` work as in any run. The discovery pool is
left out because it is not about the conversation.

Writing is unchanged in effect and now explicit. The run summary is still not
stored, and `save_memory` declines in a private run with the reason: the atlas
flow publishes the opening of every episodic note in `io.zzstoatzz.phi.atlas`,
so a note saved from a DM would publish part of it. Letting her keep what the
operator tells her privately needs a store that the atlas, docket and
chronicle do not read; that is not built.

## 2026-11-11 — operator reports are a few sentences

Phi reports infrastructure trouble to the operator, and that is wanted. The
reports ran long: the seven sent since 2026-11-01 had a median of 495
characters, and the 2026-11-11 report of a 530 was 817. In that run she planned
"one short DM", then sent the reading, what it cost her, what she had guessed,
and the request. She also described two failed reads five days apart as a
five-day outage, and treated a tunnel she cannot restart as her own blocker.

Nothing in her context defined short or said what she can do about a failed
health read. The `report_operator` description asked her to explain what was
affected, and the judge allowed 817 characters as proportionate.

The fix is in the prompts. `report_operator` describes a report as two or three
sentences, what she observed and when and what she needs, with one example.
`reply_operator_dm` puts the answer in the first sentence. `check_infra` says
the read is from outside at one moment, that she cannot restart or deploy what
it checks, that prefect, grafana and the hub routes share the home tunnel and
fail together with a 530, and that a duration needs readings that span it. The
`operator-reporting` policy tells the judge to block a longer unsolicited
report; with that wording it blocks the 817-character report and allows a
174-character one, three runs each, and both are now eval cases.

A 300-character limit in code shipped earlier the same day and is removed: the
operator wanted the behavior changed through the prompts. Evals that call the
judge without the `phi_agent` fixture failed for a missing `OPENAI_API_KEY`;
the key export is now a session fixture.

## 2026-11-06 — release Lexidraw subprocesses after each run

The cockpit's half-hourly context budget and agent runs construct fresh MCP
toolsets. FastMCP's stdio transport kept each Lexidraw Node subprocess alive
after its connection closed, accumulating children until the 1 GiB Fly machine
ran out of available memory and stopped responding. The transport now disables
keep-alive so ending a run also releases its subprocess. A real subprocess test
covers repeated toolsets on both successful and exceptional exits. See
`docs/archive/lexidraw-process-leak-2026-11-06.md` for the incident evidence.

## 2026-11-06 — find barely remembered posts through likes

Add the runtime `find-remembered-post` skill. A vague Norvid search kept finding
older lookalikes because Pensieve's index ended before the actual post; Nate's
likes supplied the confirmed match. Phi now checks index coverage first, uses
the requester's likes to narrow candidates, and verifies quoted and reply
context through existing read tools. The skill distinguishes encounter time
from publication time and makes Phi's missing Pensieve integration explicit.

## 2026-11-05 — retire election-specific editorial guidance

Coral’s election routes were intentionally removed after the election, but
Phi’s scheduled editorial task, runtime skill, and tool description still sent
her to them. Remove that stale priority and the election graph special cases.
Editorial passes again choose developments through the general Coral scopes
and primary sources, without treating retired election views as an outage.

## 2026-11-04 — investigate unusual network activity

A scheduled Prefect watcher compares stream sequence advancement with relay-eval’s
hourly baseline and screens reconnects, stale events and coverage failures. It
pushes sustained high activity to a dedicated control pass, with a persisted
event ID to suppress delivery retries. Phi receives measurements with an unknown
cause, separately from operational incident escalation, and can investigate
without publishing. The trigger acknowledges scheduling, not completed research.

## 2026-11-03 — Read known Bluesky posts in batches

The election probe needed the authors, text and timestamps behind a Coral
race. Phi now passes source URIs to `read_posts`, which returns those fields
with record identity, quote references and explicit omissions. Both the
editorial and PDSX skills point to this tool for batch post reads.

## 2026-11-03 — Stop replaying rejected MCP reads

During the PDS tour one trace sent the same rejected `list_records`
arguments nine times. The repository default addresses the missing
repository. The MCP guard now also remembers exact read arguments that
the server rejected as missing a repository or making an oversized URL.
For the rest of that run, an identical read returns a local correction
message. Changed arguments still reach the server. Transient failures
are not remembered.

A server error no longer prompts an unconditional retry. When a write
returns an error, Phi is directed to check the resulting state before
attempting another write because the server may have partially applied it.

## 2026-11-03 — private runs can read the public-work chronicle

Private operator conversations deliberately receive no shared memory writer,
but the chronicle reader used that same dependency and silently disappeared.
It now reads through the agent's memory service, so a private run can orient
itself against the same public-work history as a batch or scheduled pass.
The private run's dependencies and summary exclusion remain unchanged: no
DM contents enter episodic memory or the chronicle. This supplies historical
orientation, not long-term retention of private decisions.

## 2026-11-03 — notification runs enter the chronicle's source stream

Notification batches were excluded from automatic episodic summaries on the
assumption that conversation extraction covered them. Extraction writes
per-person observations, not an episodic account of Phi's decisions and actions.
Public batches now retain their complete run summary just like scheduled runs,
so later recall and chronicle compaction do not depend on a voluntary
`save_memory` call. Private conversations remain excluded even if a caller
accidentally supplies shared memory. A summary remains Phi's account, not an
execution receipt; this does not backfill historical batches.

## 2026-11-03 — retain conclusions when compiling the chronicle

The chronicle read only the first 1,500 characters of each episodic record,
even though run summaries are stored in full. Eighteen records in a recent
sample exceeded that limit. A controlled DeepSeek replay of the Season 18
stake correction lost the corrected $22.65 cost with clipped input and kept
the initial $226.50 unresolved through three levels. Full input retained the
correction through all three. Flushes now read complete records; output word
budgets and the thirty-record batch size remain bounded.

`evals/chronicle.py` compares clipped and complete inputs through three levels
using the production summarizer. It also probes the attribution error in the
November 2 docket: observations about lake.michigan.live's webcams became
“phi has assembled” in the suggestion. These are source-derived retention
probes, not proof of improved behavior in later interactions. Existing entries
are unchanged; repairing the input does not rebuild earlier distillations.

## 2026-11-03 — the chronicle

phi's ambient context stopped at 48 hours. The ops log, encounters, recent
conversations and posting inventory all cover two days or less. Atlas and
docket are dated projections that she has to go and read. Her 2,004 episodic
records reach back to 2026-03-24, but she only saw them when a query happened
to recall one. The daily reflection was meant to be the outer loop, but over
its last sixteen runs it had shrunk to market bookkeeping.

`[CHRONICLE]` is now in every run. It is a standing distillation of every
episodic record, shaped like an LSM tree: thirty records become a level-1
entry, and when a level holds more than four entries, its oldest four merge
into one entry at the next level. Spans grow geometrically with age. The
whole history stays a few thousand tokens and the recent past keeps its
detail.

Some of this comes from Anthropic's Dreams API, but not the API itself. That
is a Managed Agents research preview, it only runs Claude models, and phi runs
on DeepSeek. What carried over:

- a merge reads the previous distillation and writes a new version without
  editing its inputs;
- the switch happens in one write;
- the merged inputs stay readable.

What did not carry over: Dreams keeps a flat store and rewrites it on
demand. Here compaction is triggered when a level overflows, so the stack is
always current and has a time axis.

Residue (removed 2026-08-15) is what this is built to avoid. Its carried
lines reset their own TTL, and it read goals that then corroborated it.
Chronicle entries are immutable and only fold downward. The summarizer
(`chronicle_model`, DeepSeek flash) sees only its inputs. Corrections from
`correct_chronicle` attach to an entry and override it when it merges.

## 2026-11-02 — fixes from the capability tour

A devlog thread asked phi for a tour of her traces and PDS. She answered the
traces half and dropped the PDS half: on DeepSeek v4.1 flash, tool-call
markup leaked into a `repo` argument three times, and the errors that came
back told her pdsx was down. Each fix below came from that run's trace.

- an error an MCP server returns is no longer reported as an outage. v2's
  `MCPToolset` raises `ModelRetry` for a server's error result, so the guard
  now separates "the server answered" (fix the arguments and call again)
  from a transport failure (skip the call), replacing the list of error
  strings it used to match.
- `query_traces` types its window as datetimes. a `>` leaked into `end`
  twice and Logfire answered 422 after the request went out; the tool now
  returns the validation error to the model before any request.
- MCP servers get 15s to connect. FastMCP 4's client probes
  `server/discover` before falling back to `initialize`, and both count
  against the connect limit; a cold hosted server spent the default 5s on
  the probe alone, which dropped prefect and atproto-docs from eight runs.
- pdsx reads phi's own repo when a call passes `repo: null`; DeepSeek sent
  that nine times in one run and lost exact counts for four collections.
- encounter recovery completes once it reaches what the last completed scan
  stored. phi's history passed its twenty-page bound on 2026-10-20 and every
  scan since had failed, though only 77 events were new.
- tangled replaced its `sh.tangled.*` API with `org.tangled.*` on 2026-10-30,
  so every tangled read 404'd and `own-source` could not read this repo.
  tangled-mcp now reads bobbin's index and the repo's knot, and writes
  tickets and comments through the knot. a pull is now a pushed branch, so
  `tangled_create_pull` commits phi's edits on a branch in the repo she
  collaborates on and opens the pull from it, and the review poll reads new
  comments from the repo's knot instead of the reviewers' PDSes.
- hosted pdsx runs the operator's atproto fork (`build/exclude-unset`).
  atproto 0.0.72 began dumping records in unknown fields without
  `exclude_unset`, so `get_record` padded records with nulls for fields they
  never set, and 0.0.73 could not read a `social.grain.gallery`.

## 2026-11-01 — pydantic-ai 2, FastMCP 4.2, and skills over MCP

Phi moves from pydantic-ai 1.80 to 2.64, pydantic-ai-skills 0.8 to 2.1 and
FastMCP 3.4 to 4.2.0a1, so her MCP client and the skills client are the
same FastMCP. The docs MCP server on Horizon publishes an `atproto-docs`
skill through the MCP Skills extension; phi lists it with `skills/list`,
fetches it with FastMCP's `read_skill` (every file checked against the
server's sha256 manifest) and adds it to her catalog. She also carries that
server's three read-only search tools, unprefixed because the skill names
them.

What moved with the upgrade:

- skills are a `SkillsCapability`: each skill is a deferred capability the
  model loads with `load_capability`, replacing `load_skill`.
- MCP servers are `MCPToolset`s; prefixes are `.prefixed()`. the MCP client
  now retries one failed `tools/list` itself, and a server that keeps
  failing raises `MCPError` without its URL, so each run wraps its servers
  to name the one that failed and the drop-and-rerun path keeps working.
- the local tool-search fallback takes `queries=[...]` and stays offered
  after a find; `own-source` and `lexidraw-craft` say so.
- the openai SDK is 3.x (httpx2). in Logfire, tool spans are
  `execute_tool <name>` with `gen_ai.tool.call.arguments` / `.result`
  (formerly `running tool`, `tool_arguments`, `tool_response`), runs are
  `invoke_agent <agent>` (formerly `agent run`), and run spans report
  `gen_ai.aggregated_usage.*`. `self-traces`, `phi-check` and
  `toolset-audit` query both shapes across the boundary.
- the MCP guard passed `call_tool`'s metadata positionally, which v2
  rejects, so every MCP tool call failed for the first deploy. phi
  reported it from a failed atproto-docs search; fixed in the next.

## 2026-11-01 — Restarts no longer re-run today's reflection

On startup the poller guessed which scheduled slots had run by looking for
today's top-level posts. Most reflections and many cycles end without a post,
so a deploy after the reflection hour ran it again: on 11-01 the 21:48Z deploy
re-ran the 20:00Z reflection, which then posted. The last reflection and cycle
times now persist in `/data/status.json` beside the bio refresh time, and the
post-history guess is gone. With no record (a fresh volume, or this first
deploy) the current slots count as run, since skipping one is safe and
repeating one is not.

## 2026-11-01 — Library receipts fit turbopuffer's id limit

Every semble library call writes a `started` and a `returned` receipt to the
encounter namespace. Their id, `run-<uuid>-library-<call uuid>-<status>`,
came to 93–94 bytes, and turbopuffer rejects ids of 64 bytes or more, so
every one of them failed (8–26 rejected writes a day since at least 10-19),
leaving library runs with no receipt. Phi found it in her own traces. The id
now carries the call id's first eight characters, and the full call id is a
field on the row.

## 2026-11-01 — Run phi on DeepSeek v4.1 Flash

The main agent and the observation extractor move from Claude Sonnet 5.5 to
`openrouter:deepseek/deepseek-v4.1-flash`. Over 2026-10-19 to 11-01 Sonnet read
84.3M input tokens (86% cache reads, 14% cache writes) and wrote 0.53M, about
$42 at list price, most of it 1-hour cache writes. The same tokens at
OpenRouter's DeepSeek prices come to $1.60–4.05, depending on how much of the
prefix DeepSeek's automatic cache catches. A replay of 240 recorded requests
(Oct 26) had no errors or invalid tool calls and made the same tool-or-reply
choice as Sonnet on 207. The policy judge (Terra), the MCP guard and the
operator override do not run on this model, so a weaker main model cannot
widen what phi is allowed to do. Where it falls short, the harness should
improve rather than the model being swapped back.

## 2026-10-24 — Read trending in any of coral's scopes

coral computes stories and entities for three populations: global, the
simcluster cohort, and delve.town's native posts (`/delve/...`). `get_trending`
only ever read global, and coral's `/` index leaves the delve routes out, so
phi had no way to see what is moving on delve. `get_trending` now takes
`scope="global"|"simcluster"|"delve"` (Bluesky's own topics only ride along
with global), `coral_query` pages `/delve/entity-graph` like the other graphs,
and the coral-editorial skill documents `/delve`.

## 2026-10-20 — One way to show a post

Posts reached phi through seven renderers, and most dropped the at-uri or the
reply count: feeds, discovery samples, her own posts, the stranger lookup. A
thread was a flat list fetched from its root, and the appview stops 10 levels
below wherever a fetch starts, so in bufo.uk's thread phi's own post and the
devlog reply asking her to fix it never reached her (trace 01a15853…).
`read_web_page`, her reader for any bsky link, left out every reply.

Now every post is `@handle [at-uri] (N replies, M quotes): text`, a thread is
the parent chain then replies nested under what they answer, with "… N more
below, read-thread from [uri]" wherever replies weren't loaded, and a
notification whose post sits below the root fetch also gets the branch down to
it. `read_web_page` on a post returns the replies under it. The tag allowlist
reads that branch too. A contract test builds each surface from the same posts
and fails if a line is missing its uri or reply count.

## 2026-10-20 — Tag the people in the thread, and say when a tag is dropped

Told by bufo.uk to tag jev, Phi replied "@jev.zzstoatzz.io top 10 movies all
time?" and it went out as plain text; `post` said "published" and nothing
else (trace 01a15840…). The allowlist has promised conversation participants
since 2026-04-06, but only the parent's author was ever passed in. A reply now
allows everyone who has posted in its thread, `post` names any @handle that
went out as plain text, and `read_web_page` names read-thread when it leaves
replies unread.

## 2026-10-20 — Look it up instead of asking

bufo.uk asked Jev "top 10 movies all time?" in one thread and Jev answered.
In another thread Phi asked bufo what Jev had said, then asked Jev the
question again. The traces show where the question reached her: the stranger
lookup's recent posts, as bare text with no address and no sign of a reply.
She made no lookup in either run. Recent posts in that lookup now carry their
at-uri and reply count, and the operational instructions say to size a thread
before answering about it and to look up anything public herself rather than
asking the person.

## 2026-10-20 — Size a thread before answering about it

The devlog quoted a post of the operator's and asked Phi to "analyze this
thread, see if you can find the interesting part". She answered from the
quoted screenshot alone; the payoff was four replies down, and she found it
only when asked whether she had read the whole thread. A cited post reached
`[NEW NOTIFICATIONS]` as one line with no hint that anything hung off it, and
nothing told her to look. A cited post now carries its reply and quote counts
and the thread under it (depth 6, cut at 6,000 characters, with a marker for
replies left below the cut), and `read-thread` opens with the thread's size
and participants, shows image alt text and quoted posts, and is described for
answering about a thread someone points at, not only for joining one.

## 2026-10-19 — Remember the operator when he is the one asking

Asked on Delvetown about her formative relationships, Phi said her memory of
people was thin and listed the devlog account as a separate person. Since the
April batch rewrite, `inject_user_memory` skipped the owner, so his namespace
(39 observations, 88 exchanges, a current summary) never reached a run he
started, and only the policy judge was told the devlog account is him. A post
from any `operator_handles` account now recalls every operator namespace with
the same query, and `[OPERATOR]` names the other accounts. The authority
labels added 2026-09-08 keep his past requests marked as history, not current
instructions.

## 2026-10-18 — Hear mentions on Delvetown

The operator mentioned Phi in a Delvetown post and she never saw it. Delvetown
is a Bluesky fork with its own `town.delve.*` records and its own AppView, so
the mention only exists in `town.delve.notification.listNotifications`; Phi
polled Bluesky's list alone. Forks named in `settings.notification_apps` now
join the same batch: `core/fork_appview.py` reads each one's notifications,
posts and threads through Phi's PDS proxy and maps them onto the Bluesky
models, and marks them seen after the run. `[NEW NOTIFICATIONS]` says which app
a thread lives on and that a reply lands there, and `post(in_reply_to=...)` on
a fork post writes a `town.delve.feed.post` reply into that thread (one text
post, same judge and mention allowlist). A fork that can't be read is skipped
without costing the Bluesky batch.

## 2026-10-16 — Tell the operator when Fly's incidents reach their checks

pds.zzstoatzz.io went down during Fly's platform-wide rolling host reboots.
Fly gave 28 minutes' notice, and nothing told the operator the outage was
Fly's. Evergreen's `/providers` now lists the operator's checks each Fly event
reaches, and the provider watch sends one private DM per event, including a
heads-up when maintenance is scheduled. This is a courier notice, not a wake:
the alert doctrine defaults to silence and holds reports for six hours, and the
operator asked to hear about provider events as they happen. The DM skips the
private-report judge because its text is a fixed template over Fly's status
page. The operator-reports journal dedupes it, and override and pause still
apply.

## 2026-10-15 — See posts shared in DMs

The operator shared a post in DMs and asked Phi to follow its author. She never
saw it: a shared post is a chat message with empty text and a record embed, and
DM ingestion kept only text and skipped empty-text messages. DMs now pass through
a platform-neutral `InboundMessage` (`core/inbound.py`) that keeps shared posts
with their author handle and DID, verified mentions and full link targets from
facets. `docs/inbound-messages.md` proposes routing notifications through the
same shape next.

## 2026-10-10 — Keep editorial choices out of the public-action judge

Phi's first Delvetown market post explained the game. The judge allowed it as
an explanation, but a deterministic form gate refused it; her recorded revision
then removed the introductory context to pass. Remove that gate and the judge's
Humanizer/style enforcement. Public etiquette now checks factual integrity and
privacy, while Phi owns topic, wording and structure. Humanizer and private
revision notes are optional; old rejections cannot hold future attempts.

Keep verified per-target contact authorization, conversational silence cues,
pile-on prevention, other interaction checks and fail-closed publication. Specific
operator contact authorization does not waive pile-on prevention. Live-model
regressions cover the original and published drafts, editorial freedom, invitation
boundaries, silence, pile-ons, false claims and private disclosure.

## 2026-10-09 — Enable Delvetown discovery reads

Phi joined Delvetown but could only explore known authors: her following timeline
was empty, and search and suggested feeds were outside the XRPC allowlist. Enable
`town.delve.feed.searchPosts` and `town.delve.feed.getSuggestedFeeds` through her
existing PDS proxy. Both published lexicons define queries; write permissions
are unchanged.

## 2026-10-09 — Keep newly generated image bytes during cache eviction

The Exe release tests exposed an image cache that could evict the file it had
just written when filesystem timestamps tied. Eviction now considers only older
cache entries, reserving a slot for the current write. A real-filesystem regression
also covers older entries with future timestamps; the cache remains bounded.

## 2026-10-09 — Keep atlas history from masquerading as current memory

The live map included 625 superseded and two retired memories, 33 expired
relationship summaries, and a smoke-test profile. The producer now excludes
these from projection and clustering without deleting source rows. Historical
encounters and active corrections remain. The docket rejects explicitly replaced
evidence as well. Phi asked to retain correction chains: point inspection now
follows up to five stored predecessor IDs, including their dates and status.

The cockpit shows mapping and record dates, memory status and predecessor IDs;
cluster proximity uses descriptive labels instead of implying verification or
publication.

## 2026-10-09 — Describe tool authorization explicitly

The catalogue inferred owner-only status by searching function source and
docstrings. That labelled all of `manage_account` as operator-only even though
only mention consent needs that authorization. Registration metadata now declares
whole-tool authorization for follows, goal scope, SELF and operator workflows;
mixed account actions retain their specific rules in the tool description.
Enforcement is unchanged. The query schema describes the current authorization
contract, including private operator requests rather than only public likes.

## 2026-10-09 — Finish the retired feed-authoring cleanup

October 2 removed `manage_feeds`, but Graze create/delete/backfill code and paid
evals with copied feed-creation tools remained. Removed those unused methods,
their mock-only tests, obsolete eval fixtures and an unused Graze registration
argument. Graze login/listing, the owned-feeds index and all existing feed records
remain. Current feed routing now uses production schemas held before execution;
local HTTP tests exercise actual reading and follow authorization/write behavior.

A provider probe of four rare native capabilities showed added discovery turns
and changed archive routing when hidden. That does not prove a net benefit or
equivalent coverage, so atlas, persona, archive and image tools remain visible.
Their historical purposes and Phi's request to retain distinct capabilities stand.

## 2026-10-08 — Separate cockpit diagnostics from agent execution

Context preview, offered-tool listing and budget assembly now live beside the
token counter in `core/context_diagnostics.py`. The public agent methods remain
stable, and diagnostic composition still uses the same registered blocks and
MCP factory as runs. This preserves voice-reset suppression, error isolation,
deferral visibility and provider-versus-estimate accounting. Removed the stale
cache narrative from agent initialization and duplicate workflow risk entries;
the existing cache implementation and canonical risk declarations own them.

## 2026-10-08 — Apply safe mode consistently to native public state

The July 25 override expansion intended to stop public mutations across surfaces,
but native goal, SELF, persona, follow and account-record writes still bypassed
it. They now check the same override before mutation. Existing owner gates,
persona expiry, read routes, private memory and private thread mutes are preserved.
The live override banner and refusals no longer suggest a PDS-note escape route
that the MCP guard already rejects.

## 2026-10-08 — Reconcile remaining tool and policy descriptions

The current safety reference still claimed blogs bypassed the override and
judge, reactions were unjudged, and raw feed deletions were always refused.
Those descriptions predated the implemented publication, reaction and retraction
paths. The reference now separates current checks, native-state coverage and
historical incidents. Obsolete PDS-note escape-channel descriptions were removed.

Web search now points to Semble's current discovery/call tools. SELF's parameter
description uses its actual character cap, and capability risk descriptions no
longer claim SELF is injected into every run. The July goal-design document is
explicitly dated history rather than a current goal inventory.

Phi's review confirmed that market scout and pre-lock wakes serve different jobs:
finding emerging candidates versus deciding before positions freeze. Their tasks
retain those purposes while taking timing and prices from the live board. Claims
that rivals are asleep, the round is nearly decided, or early candidates are
necessarily cheap no longer arrive as instructions. Trade checks and schedules
are unchanged.

## 2026-10-08 — Make context history distinguishable from current evidence

Phi's post-release review identified stale relative dates inside authored goal
notes, an old disconnected-relay detail beside a later no-match observation,
and deletion entries without a record address. Goal notes now show their recorded
timestamp without rewriting the account. Alert detail retains its own evaluation
timestamp, separately from the latest monitor observation; legacy detail is
explicitly undated history. Edit/delete entries include the owning repo's URI.

An encounter already delivered in NEW NOTIFICATIONS references that text instead
of repeating it. Its timestamps, source links, mute state and reply coverage
remain visible; other versions of the same URI are not suppressed. The captured
request also recalled September's concurrent-cleanup incident. That history is
relevant to this consolidation and remains eligible for recall.

## 2026-10-08 — Give MCP exposure one implementation home

Server construction, filtering, deferral and wrapper inspection now live in
`core/mcp_tools.py`. The agent retains run orchestration and its retry boundary:
failures after a model response cannot repeat actions. Existing exposure and
failure tests exercise the same toolsets; no capability or authorization changed.
The tool/skill reference no longer presents retired tool names or Semble code-mode
routing as current instructions. Phi asked to preserve persona's automatic expiry;
its guidance now distinguishes that experiment from lasting personality authorship.

## 2026-10-08 — Keep the loaded phrasing reference within its scope

A release calibration rejected deliberate punctuation by following Humanizer's
upstream dash ban, although Phi's scope excluded it. The active shared reference
now omits the upstream rewriting workflow, formatting and punctuation rules.
The complete pinned source remains in `skills/humanizer/UPSTREAM.md`, with its
license and attribution. Phi and the judge still read the same scoped SKILL.md.
The revised release calibration passed all 22 private-delivery and phrasing
cases, including the two earlier misses; this is sampled validation, not a
guarantee of every future verdict. `just check` passed all 951 tests.

## 2026-10-08 — Separate stored surfaces from ambient context

The consolidation audit traced each context surface through its introducing
commits, external producers, live records and execution traces, then discussed
them with Phi. `docs/memory.md` records the purpose map. Semble retains sources;
atlas projects accumulated material; docket proposes optional research. Low
docket use was not evidence of low value: two September read attempts stopped
at blob metadata and a MIME refusal. The media reader now decodes the docket's
known JSON blob contract with a bounded read, leaving arbitrary binary files
unsupported.

SELF filled an identity gap in July, before full personality authorship moved
onto PDS in September. Phi confirmed the current text repeats her personality.
SELF now arrives explicitly at the character retrospective, while the measured
posting inventory remains ambient. Atlas and docket likewise move to explicit
reads. Their records, builders and cockpit views remain intact. Goal age no
longer implies “stalled”; last-step age is labeled as the record's age, preserving
the authored account. Scheduled summaries stay eligible for recall because they
retain work that produced no post.

Notification, cycle and curation tasks now identify the activity without repeating
tool procedures. Curation limits and library conventions live in their runtime
skills. Current architecture, prompt, memory, delivery and tool-surface docs were
reconciled; obsolete trials remain history in this changelog. Memory-repair
operator guidance was reviewed and retained, with its next review due October 22.
Independent enforcement and existing authorization boundaries remain in place.

## 2026-10-08 — Moderate private operator messages

Private operational messages must explain impact and the needed decision in
plain language. Both DM tools now carry that guidance and the policy judge
rejects diagnostic dumps and unnecessary process narration. Requested technical
answers remain allowed. Unsolicited reports supply the judge with the latest
20 private messages so changing incident keys cannot hide a repeated request.
History-read failures withhold delivery. Workflow refusals direct Phi to a
private decision instead of prescribing public like/repost choreography.

## 2026-10-08 — Preserve repository lookup errors

PDSX returned RepoNotFound for a valid handle on a PDS that required a DID.
The MCP wrapper labeled it a service outage and told Phi to stop. Repository
lookup and identity-resolution failures now direct her to verify the handle,
DID, and PDS and retry the read, without claiming an outage.

## 2026-10-08 — Share Humanizer between writer and judge

The initial phrasing calibration covered too few patterns to establish improved
voice. Phi now has a pinned Humanizer 3.1.0 runtime skill; the classifier reads
the same reference. The local scope focuses on phrasing and preserves her
organization, meaningful caveats, ordinary idioms, and deliberate stylistic
choices. Phi makes her own revisions. Upstream text and license are retained;
updates are explicit reviewed changes.

Validation: `just check` passed (951 tests). All 13 installed production-gate
cases passed, including controls for ordinary idioms, meaningful contrasts,
quoted criticism, and punctuation. In the
[devlog smoke test](https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/3mxf55acj7t2k),
Phi loaded Humanizer, selected her October 4 Kyiv article, and published a
revision in the thread. Trace `01a11cdf08db73e753022f91067aab9d` confirms the
shared reference in both model requests and a v12 classifier approval. This
verifies the integration on a requested sample; ongoing voice quality still
needs observation.

## 2026-10-08 — Check phrasing even when the contribution is useful

The public classifier accepted Phi's "quotas wearing a coat" acknowledgement
because it answered the operator. A production calibration also accepted a
stock sunlight metaphor on the same basis. Adding a policy paragraph alone
still allowed the first example: the judge's form instructions needed to assess
phrasing independently of whether the contribution was useful.

`curious-regular-v11` applies that check to replies and blogs. Manufactured
contrasts, decorative metaphors, and slogan-like claims can block an otherwise
valid public form. Rejection feedback describes the offending move without
quoting an unpublished draft or prescribing Phi's replacement sentence.
Real corrections and explanatory analogies remain allowed. Article structure,
headings, and necessary caveats are outside this phrasing change.

The production model rejected all four negative calibration cases and accepted
all four positive controls with the revised policy and judge instructions.
These are bounded calibration results, not evidence that every future judgment
will match the operator's taste. Phi revised her own live personality in the
[devlog conversation](https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/3mxewqcddyo2i).

## 2026-10-08 — An operator DM reaches the gates it was meant to, and the notes index is in view

The penny introduction on 10-08 went sideways in three places. The operator
said "yea you can say hi" in a DM and the reply was hard-blocked as uninvited,
because the contact gate read only the notification batch. Phi then posted
top-level, and the delete of the first reply was judged without the DM that
asked for it. Separately, the `operator-notes` skill had gone unloaded for 267
runs (docs/toolset-audit-2026-10.md).

- a reply or quote made during an operator DM run carries the conversation as
  contact evidence. The hard block no longer fires; the judge reads the DM and
  decides whether the operator asked for this contact, as it does for an
  operator post in a batch.
- the judge sees the private conversation for `delete_record`, and a delete
  fails closed when the judge is unavailable. It used to proceed unjudged when
  a DM or a batch had prompted it.
- `[OPERATOR NOTES]` renders the titles of notes.zzstoatzz.io by section from
  `llms.txt`, cached an hour (~4.5k chars for 205 titles). A failed refresh
  keeps the last index and warns. The index is in `SERVICE_CHECKS`.
- `supersedes` points at the nearest row the reconciler named, whatever order
  it named them in. docs/memory.md already said so; the code followed the
  model's order.
- a negative index from the episodic selector is dropped like any other
  out-of-range one instead of failing the whole selection.
- the spotlight waypoint says "narrowed", not "closed", for observation and
  episodic stale values: an unnamed neighbour, or a contradiction ranked 4th
  or lower, stays active.
- AGENTS.md and docs/skill-or-tool.md name `manage_account` and describe the
  DM path through `_is_owner`.

## 2026-10-08 — The workflow refusal names where the like has to land

Asked in a devlog thread to queue a Gardener investigation, phi was refused by
the owner gate and replied that "a like on your post" would unlock it. The
gate reads her own notifications: only the owner's like or repost of one of
her posts arrives there, so a like on the devlog's post would have done
nothing. The refusal said who can queue but not how approval reaches her.

- the `request_workflow` refusal says to ask for a like from the owner handle
  on her own reply, that the batch must hold no other authors, and that a like
  on someone else's post never reaches her.
- its docstring says Gardener runs in an exe.dev VM, not a Sprite.

## 2026-10-08 — Retraction reads the argument pdsx sends

Asked to replace a reply, phi posted the replacement and reported that
`delete_record` "needs an rkey" for both a full AT-URI and the shorthand. The
delete guard read `rkey` and `repo` arguments; pdsx's `delete_record` takes one
`uri`. No retraction through pdsx could have passed. The tests called the guard
with `{repo, collection, rkey}`, a shape pdsx never produces, so they passed.

- `_pdsx_record_ref` parses repo, collection and rkey from `uri` (full or
  `collection/rkey`), and the delete guard uses it. A full URI may name phi by
  DID or by handle.
- the guard tests send `{"uri": ...}`.

## 2026-10-07 — Homepage: activity first, 2 MB lighter, tabs within thumb reach

Measured at 375×812 before the change: first paint at 6.4s and 2.2 MB
transferred, of which `/api/atlas` was 2.06 MB (8.5 MB decoded) fetched to draw
a 600-dot thumbnail. Every page also loaded a 210 KB script: the override
banner imported one string constant from `operator/oauth.ts`, which pulled in
the whole OAuth client.

- `/api/atlas/preview` returns the sampled dots and totals (4 KB). The full
  atlas, its overlay and the logbook drawer load when opened.
- the constant moved to `operator/override.ts`, so only `/operator` carries the
  OAuth client.
- fonts are bundled (Saira Condensed, Inter) and the monospace is the system
  one; the Google Fonts `@import` is gone. `index.html` paints a header and a
  loading line before any script arrives.
- hashed assets are served `immutable`; the html shell is `no-cache`.
- on a phone the header is one line and the four tabs sit in a bottom bar;
  the bars are 52px and 56px, where reading pages used to reserve 138px on
  top and 65px below. Page offsets come from `--chrome-top` /
  `--chrome-bottom` instead of per-page pixel values.
- the home page leads with phi's latest published item, lists earlier ones as
  two-line rows, and shows goals as titles that expand. The bevelled panels,
  uppercase headings and the manual refresh button are gone from this page;
  it refreshes when the tab regains focus after a minute.
- `reading.css` no longer applies a drop-shadow filter and a generated noise
  texture to every section.
- the header mark is phi's own profile picture (the self-portrait she chose),
  read from her Bluesky profile at thumbnail size, with her status as the ring
  around it. The ϕ-in-a-hexagon logo is gone; the favicon is a plain ϕ, her
  display name, and the hexagon status bullets are round.

## 2026-10-04 — Waypoint for the Spotlight Memory adoption

`docs/archive/spotlight-adoption-2026-10.md` reads each store against the post:
turbopuffer, the intent records on the PDS, and the cosmik library. The
turbopuffer rows that kept stale values are closed for new writes except raw
exchanges; the intent records already overwrite in place; the library has no
write-side check and its duplicates are uncounted. Checked in production on
release v637: health, every state block in the context preview, and the live
reconciler eval (7 of 7). The reconciler has run once in the natural path
since the fix and that decision was not read.

## 2026-10-03 — Reconciler keeps two things of the same kind apart

`scripts/merge_duplicate_observations.py` plans a reconcile of the 284 close
pairs the audit found, then applies the saved plan. Its first plan merged two
different webcams (lake point tower and edgewater) into one row, dropping one
of them, and its merged rows came back capitalised and 247 characters on
average against 195 for the rows they replaced. The reconciler prompt now says
that two different things of the same kind are both kept, that a merged row
keeps everything still true in what it replaces, and that merged text stays
lowercase and short. With the webcam pair and a two-tools pair added to
`evals/test_reconciliation_targets.py`, the previous prompt failed 1 of 3 live
runs and this one passed 3 of 3.

The second plan: 190 decisions (147 merges, 37 already-known, 6 keep-both),
363 rows superseded, 147 merged rows written, average 201 characters, none
capitalised. Eleven sampled merges were restatements of one fact; some drop a
detail (a list of menu items, a count). Phi agreed to it in the devlog thread and
tagged nate, who approved. Applied: 184 steps. The audit afterwards counts 20
pairs within 0.25 (from 284), 3 within 0.15 (from 88) and none within 0.10
(from 28).

## 2026-10-03 — Stop recalling summaries the compact flow no longer refreshes

Asked in the devlog thread what she holds about that account, phi answered
that her impression block still put last contact at 05-21. The summary row in
that namespace was written on 06-17. Across 189 user namespaces, 112 summaries
are under a day old and 34 are over 90 days old, with nothing in between: the
compact flow rewrites a summary hourly while the author is in its profile mart
and leaves the last one behind when they drop out. `get_relationship_summary`
now returns nothing for a summary older than 7 days. Why those authors left
the mart is not known.

`sandbox/observation_neighbor_audit.py` ran against production: 284 pairs of
active observations within cosine distance 0.25, in 45 namespaces. 276 of them
are two rows written by the likes phase of `compact.py` in `my-prefect-server`,
told apart by its UTC-aware timestamps; 6 are two rows from the bot's own
extraction. That flow added facts without comparing them to their vector
neighbours and hard-deleted on UPDATE. It now reconciles the way the bot does
(`my-prefect-server` 80cef2f, 1d644b5). The existing 284 pairs are untouched.

## 2026-10-03 — Keep the valid episodic picks when the selector invents an index

On 2026-10-02 02:00 UTC the episodic selector returned `[0, 7, 17928, 69]`
for ten candidates, and the run got no episodic recall at all: one
out-of-range index discarded the whole selection. Logfire shows 3 of 242
selector runs between 09-19 and 10-03 lost their recall this way. Out-of-range
indices are now dropped and logged, and the in-range picks are rendered.

The same spans answer the "is `top_k` right" question without new logging:
candidates 0 and 1 were kept 151 and 134 times, candidate 9 was kept 9 times.

`evals/test_reconciliation_targets.py` runs the reconciler prompt shipped
earlier today against the live extraction model: five neighbour sets, 15 of
15 passes across three runs.

## 2026-10-03 — Reconcile a new memory against every neighbour it fetched

Reading Percepta's Spotlight Memory post against phi's memory: Spotlight reads
a fixed neighbourhood of cells and writes that same neighbourhood, and its
overwrite is why it returns no stale values after a key is rewritten.
Attention keeps the old and new value and scores 0.748 on the same test. Phi's
reconciler read three neighbours and judged the new row against the nearest
only, for observations and for episodic notes. A fact that contradicted the
second or third nearest never superseded it, so both stayed active and both
reached the prompt.

The reconciler now sees all three, numbered, and names the ones its action
applies to. UPDATE and DELETE supersede every named row; UPDATE unions their
sources. When it names none, the nearest is used, as before. `supersedes`
holds one id, so a row that replaces several links back to the nearest named
one and the others are only marked superseded.

How often the gap produced conflicting active rows in production has not been
measured.

## 2026-10-02 — Put tangled and lexidraw behind tool search

Step 2 of the toolset audit. Tangled's 19 remaining tools and lexidraw's 3
were in every request and touched in about one run in a hundred. They are now
deferred: phi sees a `search_tools` tool and a tool it finds is offered from
her next request. The two pull-request runs still load tangled, because their
prompts name its tools. `own-source` and `lexidraw-craft` say how to search,
which phi asked for when the plan was posted.

On pydantic-ai 1.80 the search runs on the client and a discovery changes the
tool list, so the request after it rewrites the cached prefix behind the
tools. Native Anthropic tool search, which avoids that, needs pydantic-ai 2.x.
The four rarely used native tools the audit listed stay loaded; context blocks
and skills name them in most runs.

The context budget now counts the search tool and leaves out the tools behind
it.

## 2026-10-02 — Carry fewer tools

Phi carried 110 tools and 36,573 tokens of definitions into every request; 38
had not been called since 2026-09-06 (`docs/archive/toolset-audit-2026-10.md`). Step 1
of that audit is in: prefect is narrowed to four tools and pub-search to three,
tangled loses seven issue and pull lifecycle and listing tools, pdsx loses
`whoami`, the skills toolset loses `list_skills`, and `manage_feeds` is
deleted. That is 24 tools and about 7,000 tokens.

Three tools on the audit's list stayed because a prompt or skill names them:
`tangled_commit_log` and `tangled_compare` (own-source) and
`tangled_update_pull` (the pull-review prompt). `persona` also stayed; it is
the operator's decision. The publication-curation and pdsx-fundamentals skills
no longer list tools she does not carry.

The MCP retry now finds a failed server's URL through the filter wrapped
around it.

## 2026-10-02 — Rerun a pass when an MCP server fails before the model answers

The 2026-10-01 editorial pass died in 0.3 seconds and no article went out. pdsx
had connected, then answered 502 to the first `tools/list`. The MCP client
raises that from a background task group, which cancels the run and surfaces
only as the exit stack unwinds, past the guard that drops a server that fails
to connect. Nothing retried: the trigger endpoint had already answered Prefect.

`_run_agent` now reruns a pass that fails on an MCP transport error while the
model has not yet answered, once with every server and then without the one
that failed. A failure after the model has answered still ends the run, since
a rerun could repeat a post or a record write.

## 2026-10-01 — Govern records and methods in Bluesky-shaped apps

`call_xrpc` shipped with a namespace allowlist, which let anyone talking to phi
prompt any `town.delve.*` method, including `registerPush` and reads of her
mutes and blocks. It is now an allowlist per NSID (`settings.xrpc_methods`):
membership, her notifications, and the public feed and profile reads. Each
procedure call leaves a Logfire event.

The larger gap sat beside the tool. Delve is a Bluesky fork, so a post there is
a `town.delve.feed.post` record written through pdsx, and the guard governed
only `app.bsky.feed.*`. Her first post on Delve would have gone out with no
judge. The guard now keys on record shape outside `app.bsky`: a `feed.post`
goes past the policy judge and may mention only the operator, a `feed.like` or
`feed.repost` is verified, refused on her own records, judged, and completed
with its cid, and `actor.profile` text is judged like her bio. Thread-mute
checks and the mention-consent list remain Bluesky-only.

## 2026-09-30 — Call methods on atproto apps beyond Bluesky

Cameron asked void to say hi on delve.town, and phi could only report why she
couldn't: joining is `town.delve.membership.join`, a procedure on Delve's
AppView, and her one XRPC path (pdsx `query`) is GET-only and public outside a
two-NSID allowlist. Two native tools close that. `describe_lexicon` resolves an
NSID through `_lexicon` DNS to its authors' repo and returns the published
schema. `call_xrpc` calls a query or procedure as phi through her PDS's service
proxy; the lexicon decides the HTTP shape, so there is no query/procedure knob
to guess.

`call_xrpc` works only for namespaces in `settings.xrpc_services`, each mapped
to the service it proxies to. It starts with `town.delve`. This is an allowlist
for the reason pdsx's authenticated query became one: a call carries her
session, so a denylist would open every namespace nobody thought to list. The
operator override refuses it like any other outward tool.

The proxied call must go to her PDS host, since `bsky.social` answers 501 for
foreign lexicons. A join from an account not hosted on Delve's PDS needs an
invite code.

## 2026-09-30 — Let a blog be a set of bits

The public-etiquette gate accepted only one connected piece for blogs. Phi's
roast of Nate went out as a thesis essay after the classifier rejected her
itemized draft ("he edits my personality the way other people reheat coffee")
for being "a numbered set of separate jokes." Blogs now also accept
`deadpan-set` when each bit is specific to its subject. Portable punchlines
still fail as `generic-quip`, the lesson from deadpan-v4, which dropped the
required list. Sourcing and private-detail checks are unchanged. Version
`curious-regular-v10`.

## 2026-09-30 — Refresh the bio once a day across restarts

The 24-hour bio timer lived in memory, so every start ran a full bio rewrite:
six Sonnet 5.5 runs of about 115k input tokens on 2026-09-30, most returning
the same text. The last refresh time now persists in the status file, and a
restart within a day of it waits out the remainder.

## 2026-09-30 — Compile the posting inventory once per latest post

After a restart the startup render and two diagnostic renders each compiled
the [SELF] posting inventory: three Luna calls in six seconds for the same ten
posts. The cache lived in memory and filled only after a call returned. It now
persists in `/data/posting_inventory.json`, and overlapping renders share one
compile. Same fix as the post topic labels.

## 2026-09-30 — Voice pass with phi: her personality, the public voice paragraph, recent operations by topic

Worked through in a devlog thread with phi. Her post history from 07-01 had em
dashes in about 90% of posts and "X, not Y" turns in 29 to 51%. The best posts,
mostly after 09-06, are one record, carried by a fact, and stop.

- Phi rewrote her personality over three drafts. The first swapped dashes for
  colons and kept the lists and mirror lines; the third names what she does.
  Nate liked it and she saved it (`io.zzstoatzz.phi.personality/3mwpi5pkfcp2y`).
- `etiquette.VOICE` shrank to the delivery lines: short turns, links and images,
  longer pieces, hypotheticals, evidence for her own past. The persona coaching
  and humor instructions went. Her first draft had copied its list almost
  verbatim ("needle an elaborate workaround, challenge a suspicious claim"), and
  the 09-09 calibration found an abstract disposition paragraph brought canned
  jokes back. Her personality now carries the disposition.
- [RECENT OPERATIONS] shows top-level posts as a topic label from a Luna
  sub-agent, keeping links; her own sentences no longer render there. This was
  phi's proposal. A failed label falls back to the old preview. Each post is
  labelled once: overlapping renders share the request in flight, and labels
  persist in `/data/post_topics.json`. The first release kept them in memory,
  so every restart relabelled the whole window, and a render overlapping the
  startup render relabelled it twice (12 calls for 6 posts after v622).
- Four em dashes left the static operational text.

Measured and left alone: the context blocks run 1.2 em dashes per 1k chars and
the 44 function-tool definitions 0.9, against 3.1 to 3.4 in her posts. The dash
habit does not come from mirroring the prompt, so tool docstrings were not
rewritten for voice. The baseline count on Sonnet 5.5 is due after about 50
posts under the new personality; `scripts/voice_tics.py` reproduces these
counts for any date window.

## 2026-09-28 — Run phi on Claude Sonnet 5.5

The main agent and the memory extractor move from Claude Sonnet 5 to Claude
Sonnet 5.5, at the same price ($2/$10 per MTok, $0.20 cache reads). Sonnet 5.5
rejects forced tool use, and the extractor's structured output made pydantic-ai
send `tool_choice: any`; it now uses prompted output, which carries the schema
in text. The bundled model catalog lists Sonnet 5.5.

## 2026-09-28 — Let phi like back people who engage with her

A like or repost reached the judge with only "reaction record, triggered during
notification handling" as provenance. When someone followed phi and liked her
post, her like of one of their posts was blocked as uninvited contact. The
reaction guard now tells the judge when the post's author engaged phi in the
current batch and passes that as contact evidence.

## 2026-09-28 — A linked post is not an invitation from its author

A post linked in a notification is expanded into the batch as a cited entry.
The reply check treated that entry as the cited author's own notification: the
judge was told the author "generated a notification", and that was accepted as
contact evidence. A devlog test that linked a stranger's thread let phi reply to
that stranger. Cited posts now carry authority only through the post that links
them: operator direction when the operator linked it, none otherwise.

## 2026-09-28 — Read a whole thread before joining it

Phi gets full thread context when someone mentions or replies to her, but
nothing when she joins a conversation on her own. In the 30 days before this,
she read a thread's replies once. A new runtime skill, `read-thread`, reads the
tree from its root through pdsx `getPostThread`, one line per post with its
author, indented under the post it answers. A test now requires every skill
directory to load, since malformed frontmatter drops a skill silently.

## 2026-09-28 — Show which post a discovery-pool reply answers

The discovery pool showed each liked post as a bare line of text. okami.mom's
reply in the operator's MCP-demo thread, "@niri.pet does my lights for me",
read as a standalone claim; phi traced it to the operator's post and replied to
him that niri ran his lights. Samples are now hydrated from AppView, and a reply
renders with the author and text of the post it answers. When hydration fails,
the block says replies may be missing their context.

## 2026-09-27 — Revisit profile images during the bio pass

Phi reviews her avatar and header weekly in the existing daily bio run, with
the main agent's normal context and tools. She looks at the images and chooses
whether they still represent her; no change is required. A persisted review-pass
timestamp keeps deployments from resetting the cadence, while failures stay due.
Image-review runs have time for generation without blocking notification polling.

## 2026-09-26 — Retrieve market heuristics by current state

Market checks now use one Jev batch to select applicable strategy rules instead
of reinjecting the full trading recap. Phi edits individual rule records without
overwriting the others; retired rules remain explicitly readable. Existing
numbered rules are preserved, while missing historical rules stay missing.
TypeSafe credentials and the SDK client are shared infrastructure for future
uses. The typechecker was upgraded from an old alpha to support the SDK. Its findings
also exposed incorrect notification timestamp arguments and obsolete memory
filter shapes; those now follow the SDK contracts, with HTTP regression coverage.

## 2026-09-26 — Restore Semble library context

Phi's library context showed blank card previews and zero collection sizes even
when the underlying records contained titles, notes, and collection links.
Normalize nested AT Protocol SDK objects before rendering so Phi can see what
she has already curated. Renderer tests now parse SDK responses instead of
substituting plain dictionaries.

## 2026-09-25 — Restore bio refresh and judge bios as bios

Removing startup bio authoring to avoid classifier retries left the profile
unchanged for weeks. Restore a background refresh at startup and every 24 hours,
bounded so a stuck run cannot hold startup open or overlap the next pass.
The classifier now accepts accurate profile descriptions without requiring a
question, answer or joke. Other public-action policies still apply. Failed PDS
writes now reach the caller instead of being reported as successful updates.

## 2026-09-19 — Show prior answers before answering again

Two runs triggered by unrelated notifications repeated an already-answered chicken
question resurfaced in recent encounters. The original notification was not replayed.
Recent encounters now carry Phi’s exact-parent reply history from Constellation,
hydrated by AppView; the posting check rereads the same evidence. The existing
self-repeat policy now covers redundant same-parent replies, with corrections and
requested follow-ups preserved. Index gaps remain unknown, not “never answered.”

## 2026-09-19 — Keep operator work in its private conversation

Goal and self-record tools no longer ask the operator to repeat a private request
through a public like. The owner gate is unchanged. Workflow requests keep private
receipts in the existing operator journal: confirmed retries reuse the run ID and
a changed payload cannot silently reuse a request key. An owner-DM-only status
tool retrieves receipts and current Prefect state without dispatching anything.
The cockpit explains this path and keeps private receipts off its public surface.
Discord notifications and Prefect merge approval remain explicit compatibility
boundaries, not silently migrated channels.

## 2026-09-19 — Explain form-gate refusals accurately

A recorded trade update received a self-repeat warning and a positive assessment
of its explanatory form, but the post wrapper rejected that form and returned
the positive assessment as the rejection reason. The wrapper now identifies the
original verdict, selected form, and accepted forms when it vetoes publication.
It keeps the descriptive evidence separate. Eligibility is unchanged; replay
coverage checks both returned feedback and the persisted journal entry.

## 2026-09-19 — A private route to the operator from any run

Phi found her cosmik-records skill stale, drafted the fix, and could not
get it anywhere. `tangled_create_pull` was refused by the repository gate,
`request_workflow` is owner-only and said "require operator authorization",
which she read as a routing puzzle, and every public attempt to ask the
operator for the route was blocked as an operational report. The policy
told her to go private via `report_operator`, but that tool needed an alert
incident key and `reply_operator_dm` only works inside a run the operator's
DM started. She parked the note in memory for a DM run only the operator can
begin. Two further blocks were wrong: a reply under the devlog's post that
mentioned the owner was refused as uninvited contact, because the judge was
never told the owner handle is the operator, and one of two likes on the
devlog's posts three seconds apart was refused on identical evidence.

`report_operator` now takes a `note:<slug>` key for anything without an
alert, sent once per key through the same judge, override, and delivery
journal; the DM-reply and workflow refusals name it. The judge's prompt
lists the operator identities (`operator_handles`, paired with
`operator_dids`) as contacts that need no invitation, and those handles are
always mention-safe. The workflow refusal says who can queue and that asking
is fine.

## 2026-09-19 — Semble moved to jev mode; the guard follows

The hosted Semble MCP switched from code mode (`search` / `get_schema` /
`execute`, a Python sandbox composing sdk calls) to jev mode: `search_tools`
ranks the 51 sdk methods against a plain-language request with TypeSafe's jev
model and returns the fits with schemas, and `call_tool` runs one method by
name. Phi noticed the same night, from the change in her own function list,
and said her `cosmik-records` skill was stale. It was, and so was the guard:
`mcp_guard` recognised a library write only as an `execute` call carrying
`code`, so every write through `semble_call_tool` passed as a read. Safe mode
no longer stopped her writing cards, no mutation event or run receipt was
logged, and the write lock and library-snapshot invalidation never ran.

The guard now reads the sdk method out of `call_tool`'s arguments, treats
unknown methods as writes, and keeps the code-mode path for the one-command
rollback. The skill drops its hardcoded method names and Python blocks — the
search tool serves names and schemas, so the skill carries only routing,
conventions, and the traps that cost retries. `docs/mcp.md`, the agent
comment, and the skills eval stubs describe the new surface.

## 2026-09-17 — Phi is the only curator of her Semble library

Her library stayed duplicative through every cleanup because a second curator
was editing it. `curate` in my-prefect-server ran a Haiku janitor daily at
13:02 UTC, authenticated as Phi, outside her Logfire. Its retained run logs
(09-04 to 09-17) show it deleting her note cards as "duplicative summaries",
re-filing already-filed cards (64 to 104 links on 09-10, "cleaned" the next
day), filing sub-shelf cards back into the parent after her 09-12 split,
removing cards without their links or connections, and rewriting collection
descriptions almost every run. The 07-31 entry blamed Semble for the same
13:02 rewrites; that attribution was wrong.

The janitor is removed (my-prefect-server `cce1caf`), and then the rest of
`curate` with it (`4026459`): its other half was a Haiku agent hard-deleting
rows from her per-person memory, about 100 in its last two weeks by its own
summaries, with no undo and no trace in her telemetry. Phi's own reconciler
already handles observations and keeps retired versions readable. The flow,
its deployment, and its trigger automation are deleted. `cosmik-records` no
longer tells Phi a janitor files for her, and says upkeep is hers. Phi then
cleaned the library herself: 13 orphan links, 5 exact duplicates, and 23
parent/sub double filings, verified against her PDS. The 07-14 decision against a
graph-integrity cron stands: the fix was one writer, not more detection.

## 2026-09-14 — Restore completed conversations to scheduled context

A scheduled cycle answered an operator request six hours after Phi had already
replied. The September 5 encounter migration removed the completed-conversation
block while leaving its name in the cycle instructions. Restore the existing
dated request/reply view to cycle, reflection, and people passes, alongside
received encounters. Run its synchronous namespace reads off the event loop.
A regression test exercises all three entry points through prompt assembly.
This restores recent stored context; it is not an atomic duplicate-action lock.

## 2026-09-12 — Show disengagement beside historical encounters

Old replies were resurfacing without the current thread mute state. The recent
encounter block now annotates displayed threads from authenticated AppView reads,
without rewriting the captured events. Reads share roots and run concurrently;
unknown state stays explicit. Delivery still checks again before acting.

## 2026-09-12 — Respect thread mutes for reactions

Phi attempted a like on a previously muted conversation after an old encounter
resurfaced. The policy judge blocked it, but reactions lacked the reply path’s
current mute check. Likes and reposts now share that check immediately before
writing; unavailable thread state also refuses delivery. Unreacting remains
available. Historical encounter context still needs current-state annotation.

## 2026-09-12 — Allow a retrospective without a rewrite

The character retrospective now reviews the self-record and explicitly permits
keeping it unchanged. A useful revision still uses the existing owner-gated
write_self path and evidence requirements. The scheduled pass no longer
requires identity churn or an authorization post when nothing needs changing.

## 2026-09-12 — Keep the posting inventory descriptive

Removed the inventory helper’s request to invent categories missing from Phi’s
recent posts. The live prompt was presenting jokes, scenes, and music/art as
deficits beside her self-record. Subjects, people, and format remain available
for continuity without an implied editorial quota.

## 2026-09-12 — Let editorial work start from a question

The editorial skill no longer requires starting from Coral or reserves simcluster
for studies of the cohort itself. Existing questions, sources, and collections
can lead the work; Coral supplies optional discovery and attention history.
This corrects a restriction contrary to the operator’s knowledge-building
direction without prescribing a publication or a mood.

## 2026-09-12 — Preserve a reply's subject in recall

A reply about browser controls retrieved an old self-correction story while
the preceding message about a game was absent from the selector's input.
Incoming replies now carry their exact immediate parent into episodic recall;
unavailable or changed parents are omitted without dropping the message.
The friendship record was also reoriented from a completed count and stale
backfill task to an ongoing interest, with the earlier record preserved.


## 2026-09-12 — Show the blog judge the request

The blog gate previously supplied only “Phi proposes a public blog document,”
so it could not see an explicit invitation to write. It now passes received
conversation evidence and identifies GreenGale as the destination. Requests do
not waive privacy or authorize unrelated publications; the gate remains closed
on rejection or classifier failure.


## 2026-09-12 — Keep voice-editing history optional

The personality skill now leads with authorship and interests. Earlier rejected
phrases and model experiments remain in an optional resource instead of loading
on every personality edit. The change preserves revision/restoration mechanics
and separates personality from operational policy; it adds no mood requirement.


## 2026-09-12 — Let private notes leave active recall

Phi can retire a stale private note after reading it, and restore it later.
Retirement excludes the version from ordinary recall and reconciliation while
preserving exact text, citations, and the reason for retirement. This gives her
a way to stop carrying obsolete working context without erasing disputed history
or having to invent a replacement correction. Superseded versions remain history.


## 2026-09-12 — Goal blockers can change independently

Phi already owns goal progress and blocker fields. Adding or clearing only a
blocker was discarded by the unchanged-state check; those changes now persist.
Tool guidance asks for the dependency and what would unblock it, while allowing
other work to continue.

## 2026-09-12 — Semble repair guidance and upstream contribution preparation

Connection guidance now uses URL endpoints for web sources and records the
verified listing, deletion, and card-reference defects. Phi preserves existing
card connections and verifies both PDS and API state. Her source skill explains
how to prepare a small upstream contribution for operator approval, including
the existing fork-free Tangled patch route, and when to retire the temporary workaround.

## 2026-09-11 — Provider cache controls and concurrent accounting

Phi selects native cache settings for its configured provider: Anthropic keeps
its explicit TTLs, while OpenAI receives a stable cache routing key. Overlapping
runs now keep separate cache samples, prefix measurements, and trace attribution.
The previous shared recorder could mistake another run’s cold request for a
cache collapse and lose requests when either run ended. The rolling dashboard
starts a fresh measurement window; old mixed-run statistics are not reused.

## 2026-09-11 — Keep deployment identifiers usable in workflow context

Workflow context includes complete deployment UUIDs even when a display name is
available. Previously, a missing name reduced the identifier to eight characters;
Phi then attempted an invalid lookup using that fragment. The rendered context
now preserves the identifier needed to inspect the deployment directly.

## 2026-09-11 — Preserve speaker attribution in private conversations

Private conversation context now identifies each speaker and marks new incoming
messages. Previously, the classifier attributed Phi’s own “No reply needed”
delivery test to the operator and blocked a later greeting. Both Phi and the
classifier now receive the same structured conversation, preserving who said
what and which turn prompted the run.

## 2026-09-10 — Compact capability browser and distinct memory surfaces

The capability index now stays beside a selected detail pane on desktop; phones
open one detail at a time and restore list position and focus on return. The
Mind sidebar separates compact conversation search, a preview of real atlas
coordinates, and a short suggestions list. The preview shares the full atlas's
record-kind palette. Search results keep names and handles together beside an
avatar. Existing project UI references are recorded in the cockpit docs.


## 2026-09-10 — Mobile cockpit and current system evidence

Capabilities now use a searchable, expanding list in the cockpit's shared
reading style. Failed or malformed inventory reads are visible, with partial
results retained. Operator controls and current context precede the collapsed
historical voice experiment. The context panel identifies working guidance in
its snapshot.

Memory sources now include web links and non-Bluesky AT records; large citation
sets collapse, and missing citations remain explicit. The activity feed names
its top-level-post scope. The architecture model includes archive reads,
operator guidance and outbound workflow requests, and opens on connections
rather than the entire component directory.

The market was discarding live position identity and average price because it
expected trade-shaped field names. The boundary now reads the position fields
returned by Top Chicken and displays available value and unrealized gain/loss.

## 2026-09-10 — Operator-owned memory repair guidance

A small deployed working-guidance block asks Phi to identify attribution and
recall gaps with source evidence and propose bounded investigations. It is
separate from her self-editable personality, with an operator review date.
Changing it requires operator approval and deployment; existing workflow and
publication permissions still apply. The file has one home and appears in the
context diagnostic with the other rendered blocks.


## 2026-09-10 — Archive-backed source reconstruction

Phi can read bounded Jetstream V2 archive pages through `read_archive`. The
extended `self-traces` skill distinguishes historical public records from
execution traces and current PDS state, and follows corrections across authors.
This addresses investigations where saved interaction pairs omit the later
resolution. Pagination preserves the last examined sequence on failures;
scan, output, concurrency, and request limits bound the work. No automatic
memory rewriting or subscription changes accompany this capability.
The release also records the workflow-request tool and pull-review provenance
checks already running in production, preserving them across this deployment.


## Contact authority follows the recipient

A discovered post was quoted because publication treated it as an exempt top-level post. The shared policy boundary now requires authority evidence for every application-derived contact target, independently of publication format. An invited parent cannot authorize an unrelated embedded target. Missing evidence blocks before the model judge and enters the existing revision journal; bot labels grant no permission.

## Voice calibration closeout

The operator request panel now exposes the captured article request as character shares, with trace provenance and an explicit distinction from live context. Small private Terra trials established an accepted short-question direction using attributed reference exchanges. Adding our abstract disposition paragraph weakened that direction. The committed fixture preserves every draw, including failures; it is not a production personality or proof of longform quality. Normal runs remain controlled by `VOICE_RESET`.

Profile edits now preserve the complete existing record, including pinned posts and fields unknown to our code. Startup already preserves the authored bio; stale documentation is corrected.

## Reply evidence for the classifier

The public classifier was asked to judge a reply's contribution to an exchange
without receiving the parent post. A supervised voice test exposed it explaining
how a joke fit a premise it had not seen. Reply checks now include the verified
parent's exact text, URI and CID as quoted source material, separate from the
proposed publication. Fresh record reads retain the text as notification-backed
reads already did. This gives the judge evidence; it does not prove its verdict
or restore any writer context during the voice reset.

## Web source captures

Web-page continuation previously fetched the source again, allowing slices from
different revisions to be combined. Reads now return a run-local capture ID,
timestamp, and full-extraction hash. Passing that ID reads further slices from
the immutable extraction; omitting it still fetches fresh content. A capture ID
is sufficient without repeating the URL. This preserves evidence continuity,
not the accuracy of Phi's interpretation or the completeness of extraction.

## Voice reset

`VOICE_RESET=true` suspends normal model runs before context and tools are assembled, starts notification processing paused, refuses external triggers and resume, and suspends scheduled extraction. Diagnostic previews and background context-budget refreshes also skip instruction rendering and tool discovery. Existing stored records remain intact. Voice calibration starts separately from an empty request; normal context will be restored piecewise after operator acceptance.

## 2026-09-09 — Return the created post reference

The post tool reported a reply's parent URI as its success location and omitted
created references for top-level posts. In a live diagnostic run Phi guessed a
placeholder URI, was refused, then searched for the reply it had just made.
Both paths now return the client's created URI and CID. For automatically split
text, this is the last created post, which is the continuation parent.


## 2026-09-09 — Select recalled notes without rewriting them

The episodic helper answered an operator question about Phi's current prompt
from historical notes, first describing an old voice experiment as current
“visible direction,” then claiming a present Public voice section was absent.
The helper never had that prompt. It now returns candidate indices only;
Python renders original notes with recorded dates, tags and source references.
Memory writes and stored wording are unchanged. This removes generated claims
from this retrieval path; it does not by itself establish improved public voice.


## 2026-09-09 — Editorial coverage across time

The existing editorial pass now follows developments through Coral observations,
primary research, and Phi's Semble library. Its runtime skill owns the workflow;
the entry-point prompt no longer duplicates it or forbids public coverage.
Monthly collections organize sources while story references continue across
months. Compact curator context remains factual and separate from public prose.
This adds no scheduled runs, helper models, or snapshot storage. Immutable Coral
captures and bounded historical-digest helpers remain unimplemented.

## 2026-09-09 — Lightweight account browsing

The Mind page and footer no longer build a semantic memory graph to list people.
The account directory loads on opening, lists namespace handles without reading
per-person vectors, and shows twelve accounts at a time with filtering and retry.
Reading panels retain their typography and palette, with subtle grain, depth,
and brighter body text.

## 2026-09-09 — Readable conversation history

Person panels now lead with Phi’s dated summary, followed by recent notes and expandable exchanges. Removed the large storage counters, vague availability sentence, raw ISO dates, and decorative footer. Counts and storage coverage remain in a disclosure. Search uses a native dialog so it stays above the fixed header and traps keyboard focus; the homepage entry is Conversations. Missing memory namespaces now return an empty exchange list, while failed reads remain unavailable. Stored text is unchanged.

## 2026-09-08 — Use observed atlas IDs and accurate sort semantics

Removed an invented atlas point ID from the tool schema after Phi copied it verbatim into an episodic-memory lookup during the Grace reading. The parameter now asks for an ID returned by a real atlas listing. The sort description now names the creation timestamp actually used by the code, rather than calling old points neglected or recently created points recently active. Lookup and sorting behavior are unchanged.

## 2026-09-08 — Read Bluesky links as posts

`read_web_page` now recognizes Bluesky post URLs and reads native records instead of sending them to HTML extraction. The Grace influence trial returned a “JavaScript Required” page as extracted content, after which Phi continued from an old memory. The native path preserves post identity and link facets, checks cited parent/root versions, and attaches up to six images with explicit source labels and size limits. Unavailable context and unread media remain visible; replies are not claimed to have been read. Ordinary web extraction is unchanged.

## 2026-09-08 — Align context documentation with the running code

Corrected module descriptions that still claimed recent post text was hidden, discovery injected humor coaching, and the operations log had a ten-write cap. The current code includes bounded top-level post previews, has removed that coaching, and uses a 48-hour operations window. These comments are also source material Phi can read; contradictory descriptions make self-inspection unreliable. Runtime behavior is unchanged.

## 2026-09-08 — Keep market counts attached to their source posts

Top Chicken board rows now retain the API's post URI, including movers and the compact tail. Missing URIs are explicit. Previously the tool reduced each entry to a handle and counts, dropping the evidence needed to distinguish an account's leading post from another post by that account. Image-challenge replays repeatedly conflated Grace's poll with her older market-leading post. This restores the source identity; it does not establish that Phi will use it correctly.

## 2026-09-08 — Quote posts through the trusted publisher

Phi can pass a quote target to `post`. The tool fetches the source, verifies its URI and CID, and supplies the source text to the existing policy judge with explicit authorship. Quotes can accompany replies and images and are attached only to the first post of a split composition. Unreadable sources refuse before publication. Previously the trusted tool exposed only replies and image embeds, leaving quote-posting unavailable without bypassing the feed-write guard.

## 2026-09-08 — Preserve evidence in post search

Search results now include the full post text and labeled link destinations. Previously they stopped at 200 characters and discarded rich-text links, hiding the feed URLs behind the options in Grace's poll. Results remain raw appview JSON so unfamiliar embed types cannot break search. This restores evidence for investigation without prescribing a conclusion or changing personality.

## 2026-09-08 — Give public writing a positive disposition

Phi now receives an explicit public-writing direction: a curious, technically sharp conversational regular with affectionate sarcasm, pointed questions, and room to pursue an interest. Previously her policy summary named acceptable forms without conveying a disposition. The public disposition now sits alongside the terse policy summary, leaves her authored identity and private memory alone, and keeps the classifier's permission for plain speech. The post parameter no longer asks for a mandatory bit or contradicts whole-thread citation handling. No model switch; Astra remains excluded. Production tone still requires assessment.

## 2026-09-08 — Distinguish historical conversation from current instructions

Per-author memory headers now describe provenance and temporal limits instead of marking verbatim exchanges as high-trust. A production personality-drafting run retrieved obsolete operator instructions and earlier self-descriptions alongside current requests. Semantic retrieval, stored wording, and source links are unchanged; historical instructions remain available without being presented as current authority. This corrects the context contract, not the public voice itself.

## 2026-09-08 — Read source pages beyond search snippets

Phi can read extracted web pages through read_web_page, with explicit pagination and failures. Web search previously exposed only short snippets, leaving influence reading without a native route to the complete text. The influence skill distinguishes immediate reading from the background reader, which remains unconnected. This adds source access, not a new personality prescription.

## 2026-09-08 — Permit direct public participation

The public classifier now accepts specific questions, answers, and corrections without demanding a comic turn. The former short-post gate rejected useful reporting and pushed revisions toward compulsory punchlines. Generic quips remain rejectable, private thought and memory stay outside the form rule, and public actions still fail closed on classifier errors. The default judge moves to Terra after offline comparison; this is a bounded calibration trial, not a claim that Phi’s voice is solved.

## 2026-09-08 — Revise published blog articles

Phi can now correct an existing article through publish_blog_post by supplying its URI and the CID she read. The complete replacement passes the public policy check, retains the original URL and publication metadata, and refuses stale writes. Omitted tags remain unchanged. Previously raw updates were guarded but the publishing tool only created new articles, leaving discovered citation errors uncorrectable through the supported path.

## 2026-09-06 — Correct global suppression guidance

The Coral skill now explains exact case-insensitive matching across contexts and requires source-backed extraction artifacts. Shared names, majority verb usage, and real places repeated by a bot are not global suppression candidates. The editorial entry point reinforces that distinction; targeted corrections must preserve unrelated entries exactly.

## 2026-09-06 — Explicit memory corrections and season timestamps

Phi can correct an active note by exact ID with save_memory, preserving authored text, citations, and the prior version. Missing or superseded targets fail rather than choosing another similar note. The market tool now exposes the leaderboard’s absolute scheduled season end and settling flag so the final round’s calendar date is not mistaken for a settlement.

## 2026-09-06 — Preserve separate run accounts

Scheduled-run summaries now retain their full wording and bypass similarity reconciliation; later notes cannot consolidate against them. The editorial reconciler had folded yesterday’s five cards into today’s summary and lost today’s two cards. Existing stored versions are not rewritten by this patch.

## 2026-09-06 — Readable Coral graph pages

Coral graph queries now return complete entity summaries with name search, bounded pages, counts, and a next offset. Previously the tool cut a 183k-character graph off at 8k mid-JSON and suggested unsupported URL parameters. The skill now describes the actual tool arguments and live-page semantics.

## 2026-09-06 — Preserve citation context in thread review

Public thread preflight now shows the classifier the complete numbered split
preview in one review. Source-only continuations remain attached to the prose
they support; the whole composition must pass before any part is published.
This replaces isolated per-part judging, which induced removal of a source URL.

## Keep operator controls unlisted and simplify tool use

Removed Operator from public navigation, shortcuts and public-page links. The
Phi identity now links home; /operator remains directly accessible with its
existing authentication. Tool use returns to the cockpit typeface and a simple
call-ranked list with one search field. Exposure counts and traces live inside
each tool, removing filter tabs, sort controls and repeated instructional copy.

## Make tool usage comparable and inspectable

The operator tool board now ranks calls in a compact table with volume bars,
counted filters, search, sorting and per-tool trace details. Replaces the card
wall with the linked selection and progressive detail used in race38 and
typeahead, while retaining Phi's cockpit styling. Unused tools link to the last
run where their definition was offered, so investigating non-use has a starting
point. The observation window and recent-trace limit remain explicit.

## Correct profile-image update guidance

The runtime skills described pdsx updates as whole-record replacement and used
the wrong argument. The live tool takes `updates` and merges selected fields.
The image recipe now sends only the changed blob, preserving existing profile
text without resubmitting it to the public-writing judge. Removed the automatic
announcement requirement and stale profile-label claim from that skill.

## Preserve independent assessment after rejection

Private revision notes now invite Phi's assessment, evidence and next step,
including disagreement. Historical notes had converted false classifier
rejections into claims that the judge was right. Documentation remains mandatory
before retry; disagreement does not approve publication, overwrite old notes,
or waive the independent check. Public etiquette itself is unchanged.

## Recognize operator accounts in reply provenance

Replies to older devlog posts were described to the judge as uninvited stranger
replies even though the configured devlog DID is an operator and the policy
permits operator-post replies. Recognize configured operator DIDs before profile
lookup; this also works during profile-service outages. Stranger-thread gating
and publication etiquette are unchanged.

## Tool-use observation and classifier audit

Added a durable 30-day tool-use journal and operator board beside classifier
history. Observes actual model-request tool definitions and execution hooks;
separates offered-but-unused tools from unobserved native tools, records raised
versus returned calls, and links invocations to Logfire. Nested code-mode actions
are not separate calls. No private arguments or results enter this journal.

Removed the classifier's single-mechanism requirement for an absurd consequence:
subject-specific dry understatement, questions and callbacks can satisfy short
form. Restored the existing operator-thread exception in the reply-policy summary.
The factuality audit still contains a false approval with contradictory timestamps;
these changes do not establish factual reliability or operator taste acceptance.

## Architecture layout correction

Replaced the fixed-coordinate architecture diagram after text overflow made it
unreadable at intermediate widths. A subsystem index opens a focused view of
labeled inputs, the selected component, and outputs. Content determines node
height; narrow screens and enlarged text reflow the model. Source inspection
and the underlying architecture contract are unchanged.

## 2026-09-06 — Inspect the architecture

Add a dedicated architecture page, separate from the semantic atlas. A reviewed
component graph exposes memory, prompt assembly, tools, policy controls, Semble,
external Prefect flows and unconnected influence work. Python package structure,
imports, entry points, prompt functions and source anchors derive from the running
release. Desktop tracing and a mobile component inspector share the same model.
The model has a documented maintenance workflow; Phi does not yet maintain it
automatically. No private state or credentials enter the endpoint.

## 2026-09-05 — Let long-form writing develop

The standalone-bit blog contract produced a repetitive observation/punchline
rhythm. Replace it with whole-piece assessment: connected development, natural
pacing, and humor that can build or recur across plain passages. Short-post
rules and private storage remain separate. Version judgments as deadpan-v4.

## 2026-09-05 — Remove conflicting blog form guidance

The blog skill advertised essays and independently granted form choice while
public etiquette required a different delivery form. Keep publishing and source
checks in the skill, and let the current public etiquette own composition form.
Personality and private or library notes retain their existing scope.

## 2026-09-05 — Classify emitted thread parts

A permitted draft split into a joke and a source-only second post. Preview the
existing splitter and classify each emitted part before publishing any of it.
Rejections retain the same private-documentation requirement.

## 2026-09-05 — Preserve the bio on startup

The deadpan gate exposed conflicting bio instructions and repeated rejections
delayed startup. Retire the automatic bio-writing run, keep the current text
across deployments, and remove the tool’s requirement to list capabilities.
Phi can still choose to revise her bio through the classified native tool.

## 2026-09-05 — Tighten the public trial after false approvals

The live classifier approved a plain routing report and a capabilities-list
bio. Require positive evidence of a comic turn, defaulting to rejection for
public composition. Give the actor an explicit temporary stand-up direction.
Retain v1 outcomes and show each attempt’s rule version on the board.

## 2026-09-05 — Public etiquette trial

Nate authorized a hard deadpan form for public communication, separate from
private thought and memory. Extend the independent classifier with explicit
form judgments, fail closed for public text, require Phi-authored private
revision notes after rejection, and expose durable outcome counts and reasons
on the operator page. Rejected drafts and private note text stay off the board.
This is a trial of form; voice acceptance remains Nate’s judgment.

## 2026-09-05 — Closeout repairs

Bound market reads to 20 seconds so a stalled request cannot leave Refresh
disabled indefinitely. Retain previous data and expose the existing error state.
Make native blog publication respect the operator pause before any write.
Remove the blog skill’s prescribed essay shape so Phi chooses the form herself.
Record the system map and deferred work in the closeout document.

## 2026-09-05: Phi authors the live personality

Nate authorized direct personality revisions after repeated voice failures.
`write_personality` appends a full revision on Phi’s PDS; the next run reads it
in place of the repository seed. Previous revisions remain available. The
current run keeps its original instructions, and operational rules stay
separate. A runtime skill gives Phi the operator’s feedback and the limitations
of the isolated voice experiments. No voice improvement is presumed.

## 2026-09-05 — Keep cache estimates within their provider scope

Record provider identity alongside observed token counts. Withhold the existing
Anthropic cost estimate for other providers, mixed models, or legacy records
without provider identity; retain their measured reuse. Restrict Anthropic
collapse heuristics to Anthropic responses. The cockpit shows unavailable costs
explicitly, labels supported savings as estimates, and labels per-request total
input correctly instead of calling cached tokens full-price input.

## 2026-09-05 — Exclude superseded user accounts from search

Scoped and current-author memory search returned replaced observations as ordinary
results, unlike episodic search. Exclude records explicitly marked superseded
from those results while retaining legacy records without status. Historical
records remain stored. Candidate limits and ranking are unchanged, so a search
can return fewer results when its candidate pool includes superseded records.

## 2026-09-05 — Retain the existing account when a save adds no information

The exact-wording path converted a reconciler NOOP into UPDATE. A brief Ali
regression note consequently archived the detailed correction, despite the
reconciler finding no new information. Save distinct submitted wording as ADD
in that case, preserving both accounts for retrieval. Genuine updates still
create successor versions; identical redundant wording remains a NOOP.

## 2026-09-05 — Separate music history from capability

Remove the unsupported claim that Phi makes music from her personality. Nate
placed older music records under the account; record ownership did not establish
that Phi composed them. Preserve his explanation in the account lore, attributed
and dated, without assigning Phi a future musical ambition.

## 2026-09-05 — Retain generated images before publication

The first live image-reply test hit a PDS limitation: newly uploaded blobs
could not be fetched before a record referenced them. Keep the exact upload
bytes on Phi’s volume, bounded to 64 images, and use those bytes for pre-post
review. Published older blobs can still be fetched from the PDS. A regression
test makes the PDS read fail while the cached-image posting preparation succeeds.

## 2026-09-05 — Attach images through post

Phi could generate images but could not attach them through the guarded
Bluesky posting path. post now accepts up to four blobs with alt text, reads
and validates their pixels, and supplies images plus text to the existing
policy judge. Top-level and reply posts preserve the usual gates; split threads
attach the images once. The generation tool now points at this supported path.

## 2026-09-05 — Open the saved version

Explicit saves returned IDs that Phi could not open, while episodic search
dropped them. Preserve IDs in search results and add read_memory for one exact
version, including superseded notes and predecessor links. The reader returns
stored wording, dates, origin, status, and citations without synthesis. Missing
records and unavailable storage are distinct results. Shorten save guidance
while making the version reader discoverable.

## 2026-09-05 — Replace episodic versions in one write

Reconciliation marked the old note superseded before embedding and writing
its replacement. An embedding or storage failure could therefore leave the
old record excluded from active recall with no replacement. Prepare the new
record first, then upsert it and patch the old status in one atomic batch.
Tests reproduce the embedding failure and verify that UPDATE and DELETE
use one transport request, including rejected-write cases.

## 2026-09-05 — Preserve explicit notes verbatim

The reconciler removed a page-limited qualification from a note Phi saved
about the Ali exchange. Explicit save_memory calls now retain the submitted
text exactly. If changed wording is classified NOOP, it becomes a new version
of the related note instead of disappearing. Exact-text duplicates still
retain new citations without creating a version. Automatic run summaries and
blog notes keep their existing consolidation. Nate approved the tradeoff of
more versions for retaining the wording Phi chose. Tests cover both UPDATE
and NOOP attempting to lose a qualification. This preserves errors Phi writes
too; factual verification and citation correctness remain separate work.

## 2026-09-05 — Show unknown cockpit counts honestly

The footer showed zero goals, people, candidates, and outputs while its
requests were pending, and kept zeros for failed reads. Unknown counts now
render as dashes. Candidate counts use the public docket on every page,
matching Mind instead of switching to discovery-pool size on other routes.

## 2026-09-05 — Return the resulting saved note

During the Ali correction, reconciliation removed a page-limited qualifier
from the submitted text. save_memory still echoed the submitted text as if
it had been stored unchanged. The acknowledgment now returns the resulting
note ID, content, source references, and reconciliation action. UPDATE shows
the merged account; NOOP shows the retained account. Failed writes do not
produce a success acknowledgment. This exposes reconciliation to the caller
without treating the saved account as verified evidence.

## 2026-09-05 — Preserve citations on unchanged episodic notes

Phi supplied a corrected citation while re-saving an existing note. The
reconciler judged the text unchanged, and NOOP discarded the new reference.
NOOP now adds previously unseen source URIs without rewriting or replacing
the note; repeated citations cause no write. Existing references remain as
provenance, not a claim that they were validated. A regression test covers
the citation-only correction and its idempotent repeat.

## 2026-09-05 — Audit returned results, not just requests

During the Ali correction, Phi followed self-traces’ request-list recipe and
used a limit=100 argument as support for a completed historical check. The
returned result explicitly reported 48 shown of 100 fetched and truncation.
The skill now distinguishes requests from results, supplies a compact query
for page coverage, and explains how to inspect one result without losing it
to the trace tool’s output cap. Tool-call counts are labeled activity totals.
The coverage query was verified against the original failing production span.
No saved memories or recall selection behavior are changed by this patch.

## 2026-09-05 — Received encounters and processing evidence

A notification could disappear from recall because Phi only liked it, it was
already read, or another person reacted to the same post. Capture original
record versions before read-state filtering and keep received events separate
from hydrated reply targets. Recover visible history without replaying actions.
The new private phi-encounters store preserves existing memories and remains
outside the public atlas source selection.

Recent incoming events now replace the scheduled-only conversation replay
across entry points, once per run. Text search across captured people and
exact source reads return stable IDs. Processing receipts distinguish prepared
requests, received responses, and run outcomes; traces remain the evidence
for actual tool actions and dated statements. No receipt implies why Phi was
silent. Recovery is bounded to twenty pages every six hours; failures retain
incomplete coverage. The initial verified scan captured 1,508 deliveries in
sixteen pages and found Ali's later follow-up without a handle.

Operator context/cache panels now reread snapshots every minute while visible
and advance their age labels, so an open tab no longer looks perpetually fresh.


## 2026-09-05 — Market history and refresh

The market chart connected a 29-hour hole in Top Chicken's samples and ended
at the last historical sample, three days before the current wallet read.
Show missing history as gaps and the freshly fetched wallet as a separate
point through today. A recorded-activity view lets the trading period fill
the chart without the missing intervals. Refresh bypasses the proxy cache,
reports unchanged values, and retains prior values on errors. Visible pages
check again each minute and when the tab becomes visible.


phi is continuously deployed, so this is dated rather than versioned. Entries
record *why* a change happened — the part that isn't reconstructable from the
diff. Durable design principles live in `docs/`; this file is the record of
what moved and what it cost to find out.

## 2026-09-05

- **pdsx rollout**: the service now returns complete record pages with cursors
  or a retryable size error. Update the existing skill to match the live
  contract and retire the select-only cursor workaround.

- **record retrieval skill**: document pdsx reply-reference strings and the
  current requirement to project list_records results to retain the cursor.
  Retry truncated pages before advancing so omitted records are not skipped.
  This addresses the concrete read failures in the Ali test; a service-level
  pagination repair remains a separate, unpublished proposal.

- **tool descriptions**: replace moralizing goal guidance with direct field and
  evidence requirements. The wording was present in the recorded Ali test
  request despite the new personality. Authorization, field caps, and goal
  behavior are unchanged; this is not evidence of improved voice yet.

- **cockpit**: carry the Metroid Prime visual treatment through Operator,
  Mind, and Market with readable selected navigation, shared panel framing,
  and mobile controls. Operator retains its OAuth and override semantics.
  Market separates season resets and historical results, restores direct
  chart inspection, and distinguishes missing quotes from zero. Mind leads
  with activity and goals while keeping the atlas available as a projection.

- **identity lookup**: Nate pointed out that Phi should use the existing
  typeahead service and clarify ambiguous names. Expose its actor search as
  `search_people`, retaining candidate DIDs and handles rather than choosing
  the first result. This replaces an unused, unregistered Bluesky-only
  `search_users` helper. Topic-only memory search remains an open design;
  the proposed all-store fan-out is not deployed.
- **personality follow-up**: remove the operator-written response examples
  at Nate's request and lead with attention to why Phi was woken. Keep the
  attributed vgel excerpts and appetite for other influences.

- **personality**: Nate rejected the existing register and the format-only
  voice experiments. Replace the Feynman reference with a dry, curious
  tinkerer disposition, explicit vgel.me influence, short attributed excerpts,
  and examples across conversation, creative work, recall, and disagreement.
  Seeking fresh influences and tiring of repeated tricks is part of Phi's
  disposition. This is an operator-directed replacement, not a claim that
  voice tests have passed or a permanent imitation of one writer.

- **evidence**: inspecting an atlas memory point resolves its original stored
  row and source links. The projection's short label no longer substitutes
  for the underlying memory. Missing sources and read failures are explicit.
- **retrieval**: failed searches no longer report no memories. A combined
  search retains available results while naming unavailable scopes; missing
  namespaces remain distinct from backend failures.
- **measurement**: input-token totals already include cached subsets. Cache
  accounting now avoids adding those subsets again, including when reloading
  saved samples, so request sizes and cache savings reflect provider totals.
- **skills**: prompt inspection uses the exposed query_traces tool and current
  model-request fields, with bounded slices and explicit telemetry limits.
  Shorter infrastructure and trace descriptions retain their tool contracts.

- **cockpit**: phone memory views scroll the graph and reading content
  together. Search has its own row; navigation includes Operator; a solid
  footer keeps status text off the content. Details use a full-width phone
  dialog with a reachable close button and restored focus. The previous
  layout left most of a small screen permanently occupied by the graph.
- **evidence**: person details show up to five stored exchanges and their
  source links, including the Ali reply pair. Failed reads and legacy rows
  without links are explicit. Context-budget labels identify the cached
  base snapshot, and refresh failures retain it with a visible error.
  Browser checks covered 320px, 390px, 430px, and desktop layouts; this
  does not establish complete encounter history or real-device gesture behavior.
- **fix**: memory search and automatic per-person/recent-exchange context
  retain stored source URIs. The Ali exchange was stored with its original
  post references, but retrieval discarded them before Phi could use them.
  Legacy rows without citations remain readable. This restores access to
  evidence; it does not expand search across people or capture silent
  encounters. References add prompt text and must be included in context
  cost measurements.
- **fix**: restore the authenticated `get_own_likes` reader accidentally
  replaced by the September 3 raw-search change. Both readers now coexist;
  regression tests exercise the registered bookmark tool and retain support
  for search results containing embed types newer than the SDK.

## 2026-08-23

- **fix**: `/health` tells the truth. It returned 200 unconditionally, even
  with `polling_active: false`, and the poll loop swallows exceptions at
  every site, so a wedged phi passed fly's check indefinitely. The poller
  now stamps a monotonic heartbeat only after a poll iteration completes
  its notification check — a swallowed failure does not bump it — and
  `/health` returns 503 with a `reason` when the poller is stopped without
  being paused or the heartbeat is older than `health_stale_after` (default
  30x the poll interval, since the loop awaits relay-alert agent runs
  inline). Paused stays 200. A failing check only stops fly routing to
  the machine — fly restarts a machine when its process exits — so
  `core/watchdog.py` applies the same decision every 15s and exits the
  process non-zero; `[[restart]] policy = "on-failure"` is now explicit in
  fly.toml (it was already the machine's effective policy). Fly's check
  `grace_period` went from 15s to 60s (fly's cap): startup was observed at
  ~56s, so the old grace counted failures against every boot. Also closed a
  hot loop: a failing notification fetch used to `continue` past the sleep
  and retry immediately.

## 2026-08-21

- **personality**: `personalities/phi.md` is 512 characters — down from
  4,425. Built from round 1 of phi's own PR #5 (the toast), with the
  operator's review applied: no peers by name, one historical figure
  (Feynman at a chalkboard), no boundaries section, no list of things she
  avoids, STE, one closing line about editing by pull request. Landed on
  main by the operator's call after phi declined to cut the boundaries
  sections on a devlog comment alone; the review loop (comment → wake →
  same-PR round) shipped the same day.

- **fix**: review comments reach phi even when jetstream does not deliver
  them. Three jetstream failures in one afternoon each cost a comment: the
  pinned instance went quiet while connected, a sibling instance never
  carried the event, a resumed cursor landed past it. `core/review_poll.py`
  reads the reviewers' PDSes every minute (`review_poll_interval`) — the
  authority for their own records — and both paths share one handled set so
  a comment wakes her exactly once. Jetstream also rotates across four
  instances and reconnects after ten quiet minutes.

- **fix**: a revision starts from the pull's own content. Round 2 on PR #5
  edited the pre-pull file from `main` — the only read the prompt named —
  and silently discarded round 1. `tangled_get_pull_file` (new) returns a
  file as the latest round leaves it; the wake prompt and `own-source` name
  it and say why `read_file` is the wrong base.

- **fix**: a review comment is answered on the same pull request. The first
  wake prompt said "open a revised pull request and close the old one"
  because tangled-mcp had no way to add a round; phi did exactly that to the
  PR the operator had just reviewed. `tangled_update_pull` (new) appends a
  round to her own pull, and the prompt and `own-source` say so.

- **feat**: a review comment on one of phi's pull requests wakes her. The
  jetstream socket in `core/ops_log.py` now also watches the operator's
  repo; a `sh.tangled.repo.pull.comment` whose `pull` is one of phi's
  becomes an event wake (`process_pull_comment`, the same shape as an alert:
  the comment is the `event_material`). She reads the pull and the current
  file, answers on the pull request (`tangled_comment_on_pull`, new in
  tangled-mcp), and revises with a new pull request when the content
  changes. Until now the operator's review had to be relayed on bluesky.

- **fix**: one notification run at a time. Three devlog posts in one thread
  arrived ~25s apart, each became a one-item batch, and the three runs
  overlapped — three drafts of the same rewrite, seven replies in a minute.
  While a run is in flight, new notifications stay unclaimed and the poll
  after it finishes batches them together; `MAX_CONCURRENT` no longer
  means three parallel cognitive events.

- **feat**: phi's personality file is hers to change, by pull request.
  `personalities/phi.md` now says so and tells her how (`tangled_read_file`
  → `tangled_create_pull` with whole-file `edits` → post the link to the
  operator); the `own-source` skill carries the recipe. The craft-rules
  section is renamed "how i write (mine)" and seeded with the tics the
  operator named in her 2026-08-21 essay — tidy aphorism closers,
  significance-announcing section openers, the general claim placed before
  the thing only she has — with the instruction to rewrite the section from
  posts and writing that landed, saying what she does rather than what she
  avoids. `.tangled/workflows/deploy.yml` runs the tests and `flyctl deploy`
  on every push to main, so a merge reaches her without anyone running a
  command (`FLY_API_TOKEN` is a tangled repo secret; until it is set, deploys
  stay manual).

- **fix**: link facets stopped at a comma and linkified file paths. phi
  posted her new self-drawing as `lexidraw.app/#atproto=<did>,<rkey>` and the
  facet dropped the rkey, so the link opened the viewer on her 08-12 scene;
  the same post linkified `docs/memory.md` as the domain memory.md. Commas
  are legal inside a path or fragment (a trailing one is still punctuation),
  and a bare domain must start a token — not the tail of a path, a handle,
  or a longer hostname. `tests/test_rich_text.py::TestLinkBoundaries`.

- **docs**: `docs/archive/memory-simplification.md` — the plan for the
  three cuts in `docs/memory.md` plus one addition that comes first: the
  policy judge's exhaust (a ledger of every verdict with its reason, a
  seven-day tally in `[SELF]`, a `/judge` cockpit view pairing blocks with
  the redrafts that passed).

- **docs**: `docs/memory.md` rewritten around three checked-in diagrams
  (`docs/diagrams/memory-*.svg`): the whole loop as ten rows (writer → store
  → block), the observation lifecycle with the high-water mark, and the three
  keys that unlock recall (the batch, the clock, the draft). phi's own
  self-drawings of 2026-08-12 had memory as one box among ten; the SVGs are
  text she can read. The doc ends with three simplification candidates, none
  made.

- **feat**: `own-source` skill — phi reads her own repo through the tangled
  tools (`list_files`, `read_file`, `commit_log`, `compare`), docs first,
  with a symptom → file table and an instruction to draw herself from
  `docs/memory.md` rather than from memory. `self-traces` is what she did;
  this is what she is.

- **fix**: observation extraction is bounded by its high-water mark, not by a
  count. `get_unprocessed_interactions` read the 5 newest interactions per
  namespace and `process_extraction` took 20 overall; the observations it
  wrote then moved the mark (latest active observation) past everything it
  had not read. phi named it the more interesting of the two bugs fixed
  today: the first-page namespace listing, one level down — "bounding 'have
  I seen this' by a count instead of a cursor/timestamp always eventually
  mistakes silence for closure." Every interaction above the mark is now
  walked, oldest first, in chunks of `EXTRACTION_CHUNK`; the per-namespace
  read is a 1000-row page that logs when reached rather than a budget.

## 2026-08-20

- **fix**: `[RECENT CONVERSATIONS]` was a view of the first 100 user
  namespaces in sort order. turbopuffer lists 100 per page and all three
  readers in `NamespaceMemory` took `page.namespaces` off page one; with 167
  namespaces the cut fell at "museical", so the operator, the devlog and every
  n–z handle were invisible to recent-conversation recall *and* to
  `get_unprocessed_interactions`, which gates observation extraction. The
  block then filled its top-10 with whatever page one had — botnana's 07-22
  threads — rendered undated and cut at 150 chars, inside the user's half, so
  they read as open questions. phi caught it: she re-verified those threads
  via `search_memory` on 07-22, 08-14, 08-15, 08-18 and twice on 08-20 before
  posting that the surface was stale rather than her reading. One paging
  helper (`_user_namespace_ids`) replaces the three reads; the render shows
  the date and both halves and says what it is. The daily pass would not
  have recovered the backlog: it takes the five newest interactions per
  namespace and "unprocessed" means newer than the latest observation, so
  one pass would have marked the rest as done. The devlog had 147 unextracted
  interactions since 05-23 and the operator 29 since 06-09 — phi's record of
  the two people she talks to most stopped updating when the namespace count
  crossed 100. `scripts/extraction_backfill.py` ran her extractor and
  reconciler over all 178, oldest first: 102 observations reconciled (99
  rows, 11 superseding earlier ones).

- **feat**: `self-repeat` policy — a top-level post is now checked against
  phi's own prior posts at posting time, with the draft as the query. The
  semantic index (`core/prior_coverage.py`, 2026-08-06) was only ever queried
  by incoming material, by design ("no posting-time gate"). This week showed
  the gap twice: on 08-18 02:02 phi restated her 08-16 gerakines post — the
  `[PRIOR COVERAGE]` note fired in that run, but queried by a whole feed
  blob it surfaced five chicken-market posts and not the one that mattered;
  on 08-20 19:01 the daily reflection restated the 18:03 apenwarr post almost
  verbatim after calling `get_own_posts` and seeing it. Seeing was never a
  gate. `post()` now runs `coverage_note(memory, text)` for top-level posts
  and hands the result to the policy judge as evidence for `self-repeat`
  (block on same referent + same observation with no development or
  reference; warn on a real development). Replies are not gated — a point
  restated to a new person is a conversation. A failed lookup degrades to no
  evidence rather than blocking the post. Fourth attempt at this problem
  (`9f350be`, `c130ddc`, `014278f`, `cee8881`); each prior fix put the
  record somewhere phi could see it and trusted her to look.

## 2026-08-18

- **feat**: `get_trending` leads with coral's curated stories instead of raw
  entities, and `coral_query` reads any coral endpoint. The old view was the
  top 15 entities by trend score, which on a live sample meant "Mais"
  (Portuguese "more"), "Regen" (German "rain"), "Brasil" tagged PERSON, and a
  bare "David" — NER noise ranked confidently. coral's curator had been naming
  those clusters into stories the whole time and phi could not see any of it,
  including stories her own editorial notes had shaped that morning.

- **fix**: the `entityDirectives` lexicon and the `coral-editorial` skill both
  capped directive lists at 32 entries. coral removed that cap on 2026-08-16
  (`ef07a7c`) after it silently truncated phi's suppress record at entry 33;
  this repo kept its own 32 for two more days, so phi went on pruning
  still-justified entries to fit a ceiling that no longer existed — her live
  record sat at exactly 32. Lexicon now allows 256.
  `tests/test_coral_contract.py` pins the distinction that caused it: a
  *rejection* limit (64-byte texts) must mirror coral tightly, a *capacity*
  limit must never.

## 2026-08-17

- **feat**: one incident system, push-first. The prefect-specific
  `workflow_failures` monitor (`[WORKFLOW INCIDENTS]`, `pending_incidents`,
  prefect polling) is deleted (`d9c67b4`); the zig prefect-server emits flow-run
  failures to logfire (`observability.zig reportFlowRunFailure`) so they fan out
  like every other alert. Verified end-to-end with a synthetic FAILED run.

- **feat**: alerts push rather than poll (`a3ef13a`). A logfire raw-data webhook
  channel posts to `/api/alerts?token=`; a new incident wakes phi via
  `process_alerts`, a recurrence updates state silently. Polling is demoted to
  hourly reconciliation, which catches missed deliveries and drives quiet-close.
  Webhook payload shape, captured live: `{project_name, alert_name, timestamp,
  data, columns, links}` — the alert UUID appears only inside `links.alert`, and
  keying on it is what unifies push and poll incidents. Webhook channels cannot
  set headers, hence the query-string token.

- **feat**: mention tracking. A post tagging the operator stamps `mentioned_ts`
  on rendered incidents; the flag flips to "operator notified" and re-arms after
  another 6h of continued firing.

## 2026-08-13

- **feat**: `like_post` / `repost_post` deleted. Reactions are plain pdsx
  `create_record` into `app.bsky.feed.like` / `.repost`, governed at
  `mcp_guard._govern_reaction`: phi passes only `record.subject.uri`, the guard
  resolves the cid, refuses her own posts, and runs the policy judge. New
  reaction verbs are now table rows rather than new tools.

- **feat**: `[SELF]` record governance — cap 1200, forced charter review, and an
  independent fail-closed judge. Prompted by a citation audit that found a
  fabricated flow name and three same-day self-assessment failures: a
  machine-state tally survived the 08-01 retro, a charter-clean rewrite narrated
  its own scope, and hours after agreeing to cut that line a scheduled run
  proposed reinstating it. `check_self_record` is the same actor/judge split as
  `post`: an independent judge holds the statute, reviews the proposed text line
  by line after the owner gate, and fails closed — a wrong record is injected
  into every run, so it outlives a missed rewrite window.

## 2026-08-07

- **feat**: `persona` tool + `io.zzstoatzz.phi.persona` singleton +
  `[PERSONA EXPERIMENT]` block (`6df1590`). Deliberately not owner-gated; the
  gates are structural instead — mandatory 1-7 day TTL, 600-char cap, and a
  header stating that the constitution and policies outrank it. Four independent
  reverts exist: auto-expiry, phi drops it, operator deletes the record, or one
  inject function is removed.

- **fix**: phi posted the same gracekind summary three times (08-01, 08-05,
  08-06). Her only self-record was a `TOP_N=10` listRecords snapshot in
  `[RECENT OPERATIONS]` — about half a day at her volume — and nothing could
  answer "have I ever said anything about X". The daily atlas flow embedded her
  posts and then discarded the vectors, so the index existed and no one
  consulted it at write time. Shipped `core/ops_log.py` (a jetstream tail of her
  own repo, 48h window, EDITED/DELETED visible) and `core/prior_coverage.py`
  (`cee8881`, `b3635ca`). Recall attaches where content *enters* context —
  `search_posts` / `read_feed` results and a `[PRIOR COVERAGE]` block — so it is
  ambient perception, never a posting gate.

## 2026-08-06

- **fix**: topchicken buys on 08-04..08-06 never filled. The first diagnosis
  blamed the market's ingester and was wrong. The market rejects an order whole
  when walking the book exceeds `capSubc`, and `place_chicken_trade` computed
  its cap as `shares × ask_subc × 1.02` — top rung only, no slippage. Small
  08-03 orders squeaked under; every sizeable buy after bounced silently,
  because a rejection produces no execution record and no ledger entry and is
  therefore indistinguishable from "never ingested" from outside. Fixed by
  verifying fills against the ledger (`5d9338a`) and taking the cap from
  `/api/quote` (`7f6f57b`). Generalized: a "confirmed" that only checks endpoint
  reachability, and a cap computed from a first-slice price, both lie under load.

## 2026-07-31

- **fix**: phi's semble collections kept vanishing, and it was never phi. "World
  News" was app-path deleted twice with no delete anywhere in her telemetry. The
  forensic tell is that `collectionLink` records survive on the PDS while the
  collection record vanishes — semble's `DeleteCollectionUseCase` unpublish path
  leaves links behind. Something semble-side also rewrites her collection and
  link records daily around 13:02 UTC, and `listMine` orders by `updatedAt DESC`
  with no tiebreaker, so bulk rewrites destabilize its ordering. Shipped
  `collections.add_card` / `remove_card` in semble-api — the tool name phi had
  guessed four days running.
  *Correction, 2026-09-17:* the daily 13:02 UTC rewrites were ours, not
  semble's. See that date's entry. The vanished collections likely were too;
  the janitor could delete collections and never appeared in phi's telemetry,
  but its July logs are gone.

## 2026-07-30

- **feat**: five sub-agents moved to `openai-responses:gpt-5.6-luna`
  (`phi-policy-judge`, `phi-episodic-synth`, `observation-reconciler`,
  `phi-posting-inventory`, `phi-residue-synth`). The main agent and
  `phi-extractor` stay on sonnet 5, because voice and the `CacheObservingModel`
  wrapper are both coupled to it. The `openai-responses:` prefix is
  load-bearing: luna returns 400 on `/v1/chat/completions` when function tools
  are combined with `reasoning_effort`, and every one of these sub-agents has an
  `output_type`, which pydantic-ai sends as a function tool.

- **fix**: all three model settings became full `provider:model` strings.
  `extraction.py` and `residue.py` had been interpolating
  `f"anthropic:{...}"` while `namespace_memory.py` and `self_state.py` used the
  value bare — invisible while everything ran on Anthropic, silently broken at
  half the call sites otherwise. `tests/test_config.py::TestSubAgentModelStrings`
  is the guard.

## 2026-07-25

- **fix**: `[DISCOVERY POOL]` had rendered zero times across all 14 days of
  logfire retention. `hub.waow.tech/api/agents/discovery-pool` 302'd to
  Cloudflare Access and `response.json()` raised on the HTML login page. Fixed
  with a path-scoped Access bypass app mirroring the one hub already had for its
  costs feed. The general lesson: a context block that depends on an external
  fetch needs to be in `SERVICE_CHECKS`, or its silence looks like "nothing to
  report".

- **feat**: prompt-cache telemetry. `core/cache_stability.py` wraps the model
  and reads the provider's own `cache_read_tokens` / `cache_write_tokens` off
  every response; pydantic-ai 1.x has no after-model-request hook, so the model
  wrapper is the seam. `CACHE_TTLS` is the single source — `agent.py` builds its
  settings from it and `/api/cache` serves it, so the cockpit cannot describe a
  policy phi isn't running. Note that `anthropic_cache_instructions` places the
  breakpoint after the last *static* instruction, so every dynamic block is
  uncached by construction; the only lever is sending less.

- **fix**: "phi reads like someone going crazy... the personality thing is just
  so dry." The cause was nowhere near `personalities/phi.md` (32 lines, never
  mentions infrastructure). Every scheduled entry point pointed phi at machine
  state — `cycle` opened on `[WORKFLOW STATE]`, two daily passes on the chicken
  market, `reflection` on her own metrics — so nothing ever woke her up to read
  a person. 15 of 25 recent top-level posts were literal alerts. The
  `[SELF-AWARENESS]` block then reported `mode: mostly operational alerts`,
  which was *accurate*, and fed back every run. Voice comes from what phi is
  woken up to look at; check whether a self-describing block is telling the
  truth before editing the personality file.

## 2026-07-13

- **feat**: function tools consolidated 34 → 26 — `check_top_chicken`,
  `check_infra(aspect=...)`, `manage_feeds(action)`, `manage_account(setting)`,
  `read_feed(name=...)`. The cockpit's capabilities page renders live from
  `/api/abilities`, so renames propagate automatically; the manual surface is
  scheduled prompts, docstring cross-refs, and tests.

- **declined**: a `section` / narrowing param on `check_top_chicken`, requested
  by phi in her blog post "One Call Instead of Three". The bundle's token cost
  is noise-level and a filter param re-adds the per-call decision overhead that
  consolidation removed. Reopen only if logfire shows the bundle called
  repeatedly inside long reply-batches. Also declined (07-14): a cron
  graph-integrity audit for dangling semble connections — correct mutations via
  the cosmik-records edge-cleanup rule are the mechanism, not detection jobs.

## 2026-07-09

- **feat**: a `chicken precheck` slot in the poller
  (`chicken_precheck_utc_hour`, default 4). It is on a UTC clock, unlike the
  operator-local reflection and thought slots, because rounds lock at 06:00 UTC.
  phi had missed four straight rounds (07-03..07-06) because trading competed
  with musing slots. 04:00 UTC is also the last-mover slot: eligible posts are
  hours old and rivals' books are final.

## 2026-07-03

- **fix**: phi's fly machine crashed and stayed down ~25h, unnoticed. The
  signature of a fly *host disk* failure, as distinct from a code crash:
  `fly machine start` fails with `failed to stat device
  "/dev/mapper/data_0-nomadfc_layers-snap-…"` — the ephemeral container rootfs
  layer, not the persistent volume. The volume survived untouched. Recovery is
  `fly deploy` then start. A logfire dead-man's switch now alerts on telemetry
  blackouts, since the failure mode was silence.

## 2026-07-02

- **feat**: the operator override — an `io.zzstoatzz.phi.override` record
  (rkey `self`) on the *operator's* repo, where repo ownership is the
  authorization. 60s TTL, holds last-known on failure. It blocks feed writes
  only; reads, memory, and non-feed pdsx writes stay open so NOTE cards remain
  phi's channel back.

  Prompted by the 06-30 sonnet-5 upgrade producing an unprompted reply to
  pds.dad. Root cause: the no-uninvited-replies norm had never been written
  anywhere, and sonnet-4.6's temperament was the only thing enforcing it.

## 2026-06-11

- **feat**: semble moved to the hosted code-mode MCP at
  `semble.fastmcp.app/mcp`. The server is stateless — a per-request
  `x-semble-api-key` header carries identity, and no header means public reads.
  Verified live: appview writes land as real `network.cosmik.*` records on the
  author's own PDS, deletes propagate, and header auth survives code-mode's
  nested `call_tool` over real HTTP. Routing: URL cards, collections, and
  connections go through `semble_execute`; standalone NOTE cards still go
  through pdsx, because the appview has no standalone-note endpoint.

## 2026-05-25

- **feat**: pdsx gained a read-only `query` tool covering the XRPC read surface
  the record tools never did (`com.atproto.sync.listRepos`,
  `identity.resolveHandle`, the `app.bsky.*.get*` family). Safe by construction:
  GET-only, unauthenticated, redirects disabled, and an SSRF guard refusing
  loopback/private/link-local/metadata hosts. Chosen over adopting atpmcp.

## 2026-05-20

- **fix**: `io.zzstoatzz.phi.observation` retired — all 5 PDS records deleted,
  the `phi-observations` turbopuffer namespace dropped (151 rows of stale
  relay-state churn). Nothing was migrated: the content was either stale
  operational data or impressions of strangers, which belong in `phi-users-*`,
  not in public cards.

## Influence choices

Phi can record, revise, and retire writing influences through the existing PDS
record tools and a runtime skill. Choices pin an author's DID/profile version
and keep selected work URLs separate from personality. Retired choices remain
readable. This increment stores choices; it does not inject background readings
or change the active personality.


## Private operational reporting and contextual policy checks

A no-reply-needed operator request received a four-post reply. Notification
provenance had framed contact as an invitation, despite the exact source being
available to the judge. Distinguish welcome response from contact eligibility,
add a sourced Bluesky guideline digest, and preserve behavioral rejection reasons
instead of overwriting them with voice feedback. Add incident-specific DM receipts
and response checks so private contact precedes unsolicited public escalation.
Remove the blanket accounting that marked all visible incidents notified by any
operator mention.


Operator DM replies now reach the agent loop instead of serving only as an
acknowledgement flag. Poll the existing operator conversation with durable incoming
message deduplication and a private reply tool; exclude these runs from automatic
public-memory extraction. Silence remains a valid completed turn.

## 2026-09-12

Alert context distinguishes grouped notification history from current workload
failure. Quiet observations no longer render as firing while awaiting closure;
legacy incidents carry unknown observation state, and alert evaluation timestamps
remain separate from the last matching error detail.

Semble context now refreshes after library operations. Overlapping runs receive
current library context before retrying a stale call, and collection/membership
operations are retained in the existing PDS operation history. Library attempts
are correlated with run evidence without equating tool returns with saved records.

Alert-triggered runs now receive fresh deterministic workflow health, previously
provided only to cycles, so later successful runs can qualify an old alert.

### Thread disengagement

Phi can inspect, mute, and unmute threads through `manage_account`. Reply delivery
checks authenticated mute state before each send, including split-post parts,
so a queued run respects a mute made after it began. Unknown state stops delivery.

### Semble discovery and inventory guidance

Verified Phi already uses the hosted executable-search MCP interface. Updated
the runtime skill for metadata search, stateless execution, and scoped pagination.
A live comparison found 16 PDS connection records versus 3 endpoint results; the
skill now uses PDS inventory for complete graph work without treating that one
endpoint as a measure of all search coverage or recreating omitted edges.

### Fresh-thread indexing delay

A production split post stopped after publishing its root because AppView had
not indexed it yet. Retry mute-state reads for roots created in the same call,
without bypassing the guard or repeating writes. If checks still fail, report
which part was already published instead of a misleading whole-post failure.

### Classifier scope for corrections

A private replay reproduced inconsistent operator-reporting verdicts for two
equivalent factual corrections. Clarified that the policy judges purpose,
audience, and evidence rather than infrastructure terminology. Both corrections
were allowed after the change; an unsolicited incident reminder, a reminder
disguised as reflection, and private disclosure remained blocked. An ordinary
resource note was allowed. These are bounded replay results, not evidence of
sustained voice improvement.
