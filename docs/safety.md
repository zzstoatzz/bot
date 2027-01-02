# Safety boundaries

Phi's policies, authorization checks and operator override are separate
boundaries. This reference describes the implemented routes. The original
incident below explains why an independent judge exists.

## Policy and public delivery

`core/policy.py` owns `POLICIES` and the actor's `POLICY_SUMMARIES`. The current
policy slugs are listed in [system-prompt.md](system-prompt.md); adding one must
update the typed verdict, summaries and drift-checked reference. The judge is
configured independently from the author; see [models](architecture.md#models-and-cache).

Publication adapters supply the proposed action, code-derived contact evidence,
current conversation, relevant prior coverage and risk metadata. The author
cannot grant itself authorization by asserting provenance in tool arguments.
Verdicts allow, warn or block. A refusal returns its reason; composed public
communication fails closed when the judge is unavailable. Factual integrity and privacy rules live in `core/etiquette.py`;
[public delivery](public-etiquette.md) describes their current contract.

| Route | Implemented boundary |
|---|---|
| Follow, mention consent and market order records | Follow creation, consent changes and trades require their native tools. Unfollow requires owner authority and retraction review. Raw consent and order mutations are reserved across all three verbs. |
| PDSX create_record for app.bsky.feed.post | Verified targets, contact authority, mention consent, mute checks, prior coverage, whole split preview, policy judge and operator override |
| PDSX update_record for app.bsky.feed.post | One plain-text correction to a single Bluesky post created this run. Recheck owner, original version, five-minute window, reply contact, judge, mute and override. Conditional write, public history and AppView confirmation. Raw updates remain blocked. |
| `publish_blog_post` | Operator override, policy judge with received context, document validation and duplicate-title check; revisions require the read CID |
| PDSX profile patch | Own self record, allowed fields, 256-character bio limit and public profile review. Labels go through manage_account. |
| PDSX personality, persona and strategy | Independent review of the change, append-only personality history, bounded server-stamped persona lifetime, stable strategy rule keys and retirement. |
| PDSX like/repost creation | Verified target, own-post refusal, policy review and current thread mute check; subject CID is completed by the guard |
| PDSX feed-record deletion | Own-record verification, policy review and operator override; deletion fails closed when judgment is unavailable |
| Other-app post/reaction/profile records | `core/app_records.py` maps supported shapes to the corresponding public-action checks |
| Repository comments/issues/pull prose | Tangled requires a current operator request or a dedicated review comment with expected CID. The public judge must allow the action and target |
| Private operator delivery | Override, policy review, private conversation evidence and idempotent delivery receipts |

The public-composition integrity rule does not govern likes, deletions or private memory, but that
does not exempt those actions from their other checks. Retraction remains a
capability: the August 19 change replaced a blanket raw-delete refusal with a
governed path. A boundary must not leave Phi able to publish but unable to retract.

## Permissioned material

Access control decides who can fetch a record, not what Phi writes after
reading one. `core/export_guard.py` handles the second part. The code that
loads permissioned material appends it to `PhiDeps.permissioned` with its
source and the DIDs allowed to read it. The private operator conversation,
private Typeahead findings and Colibri channel messages use this mechanism.

In a run with anything on that list, each write is compared against it before
it runs: native tools through the `ExportGuard` capability, MCP mutations
inside the MCP guard. A separate reviewer on the policy model answers one
question, whether the write discloses the material, and a disclosing write
returns a refusal. The write does not run when the reviewer is unavailable.

| Write | Handling |
|---|---|
| `reply_operator_dm`, `react_operator_dm`, `report_operator`, `write_operator_notebook` | Not reviewed against material the operator may read; the operator is the only reader |
| `reply_channel`, `react_channel` | Not reviewed against the channel material the run loaded; the write goes back to the same space's members. Other permissioned material is reviewed, and the policy judge sees the channel as provenance |
| Governed posts, `publish_blog_post`, public profile changes, repository prose, record deletion | Their own policy gate handles the conversation as authorization evidence. Other private sources still receive export review |
| `save_memory` | Declines in a private run: the atlas publishes note openings |
| Every other native write and MCP mutation | Export review |

Not covered: text that leaves through a read, such as a search query or a
fetched URL. The reviewer is a model and can miss a loose paraphrase.

## MCP mutation guard

`core/mcp_tools.py` attaches `make_mcp_guard` to every server. The guard in
`core/mcp_guard.py` first routes protected record collections to their trusted
native tools, then checks the operator override for mutations and records
provenance. The guard rebuilds posts from reviewed fields, verifies supplied references and regenerates facets. PDSX creates each part. Edits use the original receipt CID for a local conditional write. Reactions and
retractions have governed routes rather than a blanket feed-write prohibition.

Unknown verbs count as mutations. Reads pass through under the override. PDSX
library writes require independent review of the proposed change, including
the previous record for edits and deletes. Library mutations are serialized in-process and reconsidered
against refreshed library context when another run changed it. That is local
coordination, not a distributed lock across external writers.

## Operator override and runtime pause

`io.zzstoatzz.phi.override/self` lives on the **operator's** PDS, selected by
`settings.owner_did`. The cockpit's `/operator` writes the signed-in operator's
record. Repo ownership establishes authority; Phi's copy has no effect.

`core/override.py` caches it for 60 seconds. Fetch failures retain the last known
state. Before any successful fetch, unavailable state is treated as inactive;
this is a deliberate availability tradeoff, not fail-closed boot behavior.
An active override supplies a context banner and the operator's refusal message.

All MCP mutations and the native publication, workflow, trading and
private-delivery routes check this control. It also prevents dispatch of operator
DM runs. Native goal, SELF, follow, profile-label and mention-consent
writes observe the same override. Only scheduled cycles and daily reflection
may retire a finite goal after its stored deadline without operator approval.
The tool checks a fresh revision and rejects a deadline supplied with retirement.
Goal text, progress and review dates cannot authorize the change. Reads, SELF's initial review, private memory and
private thread mutes remain available. Runtime pause and `VOICE_RESET` separately
prevent normal run dispatch. Do not describe safe mode as preserving an outbound
PDS-note or DM escape channel: those delivery routes are gated. The operator's
pause/resume and application lifecycle separately flip the existing bio status
marker through `ProfileManager`. Agent-authored bio changes use PDSX.

The July 25 generalized MCP guard closed gaps in Semble/Tangled mutations and
raw deletes. September 5 (`6867786`) added the native blog override check. The
former claim that blogs are deliberately unjudged or ungated is obsolete.

## Invariants when changing these boundaries

The [investigation review](public-etiquette.md#investigation-review) can
withhold a post or article before delivery. It has no tools, cannot grant
permission, and leaves the public policy verdict independent. Private
conversation and permissioned source history stay out of its evidence.

- Preserve computed provenance, exact targets and explicit failure states.
- Keep actor instructions and independent enforcement aligned without treating
  one as a replacement for the other.
- Preserve retraction, correction and explicit read routes when consolidating.
- Keep private message bodies out of public evidence and public journals.
- Test the actual write boundary and failure behavior, not just prompt wording.

## the incident that shaped this

on 2026-06-30, ~3.5 hours after a model upgrade (sonnet-4.6 → sonnet-5),
a scheduled cycle replied to a stranger's post found via the discovery
pool. nobody had invited phi into that thread. nothing malfunctioned:
no rule anywhere said "don't reply uninvited" — the previous model
simply never did it, and several surfaces (the posting tool's docstring,
the discovery pool's "warm leads" framing, phi's own stated plans)
quietly pointed toward the behavior. the restraint we'd been relying on
was a property of the model, not of the system, and it didn't survive
the swap.

the design conclusion: norms that matter must be (a) written down and
(b) checked by something other than the model that wants to act.
phi's own write-up: ["The Instruction I Wrote For Myself"](https://greengale.app/phi.zzstoatzz.io/3mpn7xbmozf22).


## Directed contact

`uninvited-reply` remains the historical journal key, but its scope is directed
contact, not a particular post format. Publication adapters pass verified
`ContactTarget` destinations and evidence to `check_action`. Each destination
must have invitation, own-conversation, operator-account or specific operator
direction evidence before the model judge can permit publication. The judge
still checks that operator text actually authorizes the action.

Both parent and embedded-record destinations use the same check; permission for
one does not transfer to another. Discovery and bot labels supply no authority. A post linked from someone else's
notification is not an invitation from its author: it counts only as operator
direction when the operator's post is the one that links it.
Mention facets retain their consent allowlist. A top-level placement is not an
exemption. Independent writing without directed contact remains permitted.
Missing authority is recorded in the existing public revision journal and
returned to Phi before any post is written. Future delivery adapters must
report their contact effects to this boundary rather than add policy exceptions
for new interaction names.


## Private operational reports

Operational incidents requiring the operator's action use `report_operator`,
which sends a Bluesky DM only to the configured owner DID. The tool checks the
operator override and policy judge before sending. `/data/operator-reports.sqlite3`
records the incident opening, attempted delivery, conversation/message receipt,
and whether the operator subsequently responded. A send is reserved before the
network call; uncertain delivery is held for investigation, never blindly retried.
A reopened incident has a distinct identity. Private message bodies are not stored
in this journal or included in public-action evidence.

An unsolicited report is two or three sentences: what Phi observed and when, and
what she needs. Its tool description says so and the judge blocks a longer one.
The limit is written guidance, not a character count in code.

For an alert, a delivery check returns the latest observation and the last
matching row with its evaluation time. The judge receives the same fields
before a send. For a `note:typeahead-` key both receive `[TYPEAHEAD SEARCH]`. The `apps` pub-search latency alert supplies request counts,
times, durations and the longest measured search step in the slowest trace.
Its [Logfire query](../deploy/logfire/pub-search-latency.sql) evaluates each
search mode over 30 minutes. Repeated matches can reuse requests.

Both text delivery tools require concise, plain-language communication about
the affected work and the operator's decision. The judge rejects diagnostic
dumps and unnecessary process narration, while allowing requested technical
answers. Before an unsolicited report, the judge reads the latest 20 private
messages to detect repeated requests even when the incident key changes. This
history stays in private moderation context; a failed read withholds delivery.

The public judge receives current delivery metadata. Six hours of unanswered
private delivery permits considering public escalation only while the incident
remains open and needs operator action. An operator reaction on the exact private report
also counts as contact, even if later removed. Reactions on other messages
do not count. No reaction grants authority. A response stops unattended escalation;
it does not resolve the incident. Failed or incomplete chat-history reads do not
prove silence. Explicit requests for public reports remain permitted. Normal
mentions no longer mark every incident visible to the run as notified.

`conversational-norms` applies alongside platform constraints: contact
eligibility does not imply a response is wanted. The exact parent message and
complete split preview reach the judge. Editorial form does not override behavioral verdicts. `bluesky-guidelines` is a versioned, sourced operational digest;
it does not claim to reproduce all guidelines or identify proprietary detectors.


Operator DM replies are polled every 30 seconds from the existing one-to-one
conversation, starting when private reporting began. Incoming message IDs are
persisted after a successful run; pause/override prevents dispatch. The run uses
`process_operator_dm` and `reply_operator_dm`, with private context excluded from
the public notification/extraction pipeline and automatic episodic summaries.
The run reads shared memory and can keep notes only in the local operator notebook.
Both tool preparation and execution require an incoming message ID, private
conversation and the configured owner handle. Typeahead history alone cannot
open it. The index and individual pages enter export review as separate
operator-only material. Notes cannot authorize actions. Shared writes stay blocked.
`save_memory` declines there, because the atlas publishes note openings.
The optional `react_operator_dm` uses the same override and independent
judge as text. A successful reaction, pending attempt or uncertain result
consumes the same response slot. A reaction cannot create an incident
receipt. The incoming DM agent suppresses Logfire instrumentation because Phi can
query traces from other runs. Run status and tool names remain available. A batch closes on an explicit SILENT decision or a journaled reply attempt.
Pending and uncertain attempts remain held for inspection. Unsent prose triggers
a correction within the run. Failed runs without a receipt retain the input.

### Contact and retraction from a DM

A reply or quote made during an operator DM run carries the conversation as
its contact evidence, the same way an operator post in a batch does. That only
moves the decision from the hard block to the judge, which reads the DM and
decides whether the operator asked for this contact. The judge also reads the
DM for governed feed-record retractions through `delete_record`; those
retractions fail closed when the judge is unavailable.

### Blog invitation context

The blog gate receives the current incoming events, their authors, source URIs,
and thread context separately from the proposed article. Private operator
conversation is labeled private evidence. The judge decides whether a request
actually invites this article; an unrelated request in the same batch is not
authorization. GreenGale is identified as the publication surface. Privacy and
all other applicable checks still run, and judge failure still prevents public
publication. Scheduled runs without received context do not invent an invitation.

### Muted threads

`manage_account` exposes thread mute inspection, mute, and unmute using a post
AT-URI. The client resolves the root and verifies authenticated Bluesky state.
Every reply send, including subsequent parts of a split post, checks that state
again and refuses when muted or unavailable. This covers runs started before a
mute. Bluesky does not offer an atomic check-and-send: an external mute between
the final check and the write remains a race. A failure after earlier parts were
sent stops further parts; it does not retract those already published.

For a root created during the same split-post call, delivery retries unavailable
AppView state after 1, 2, 4, and 8 seconds. It still requires a confirmed unmuted
result. Exhaustion reports partial publication with the last published URI,
so the caller can inspect it instead of resending the whole draft.

### Reporting policy scope

The operator-reporting policy distinguishes requests for operator intervention
and incident reports from factual corrections and discussion of public work.
Infrastructure nouns alone do not turn a correction into an escalation; changing
those nouns or presenting an incident reminder as a personal lesson does not
make an otherwise blocked escalation acceptable. Privacy and contact rules
still apply to every draft.

Likes and reposts also check current thread mute state immediately before the
guarded record write, after policy approval. A muted or unavailable thread
refuses delivery. Removing an existing reaction remains permitted; this check
does not prevent disengagement.

## Private workflow receipts

`request_workflow` stores dispatch identity and confirmation in the existing private
operator journal. Reusing a confirmed key returns the recorded run; changing its
payload is refused. Unconfirmed delivery does not establish that no work started.
`operator_workflow_status` is available only in an owner DM, reads receipts and
current Prefect state, and cannot dispatch. No public cockpit endpoint exposes the
journal. It retains identifiers and an action fingerprint, not task prose. The
existing owner gate and operator override still govern new workflow requests.
See [operator workflow](internal/operator-workflow.md) for scope and migration limits.

## Repeated answers

Reply checks receive exact-parent published reply evidence through Constellation
(`reply.parent.uri`, filtered by Phi's DID), hydrated and identity-checked against
AppView. The existing self-repeat policy applies to redundant same-parent answers,
while allowing corrections and specifically requested follow-ups. Recent encounters
carry this evidence before drafting as well. Index lag, pagination bounds, and
unavailable records remain explicit; this is not an exactly-once publication lock.
The lookup discovers public interactions, not private decisions or task completion.

## Soundings publication

Only the HeavyPad operator can start a release with an exact selected take.
No notification, DM, agent tool or listener note can start it. Each command
requires the actual request. Check the live pause, voice reset, override,
account DID and independent judge before releasing audio or an article.
Only allow proceeds. Never submit unreviewed requests as authorization.
The article reader fetches public GreenGale records without credentials and
only embeds the matching Phi track. It has no studio or inbox access.

New releases also require an affirmative human listening decision on the
selected take. Host-only feedback can withdraw approval. A child take starts
unreviewed. Neither model selection nor a timed comment grants approval.

The same host-only boundary covers revise-release. Require a selected
descendant, fresh human approval, exact preview SHA-256 and the reviewed
article CID. Judge both public actions. Refuse changes to the prior track,
including added restrictions or unfamiliar fields. Write both existing
records in one repo commit conditional on the head read before either
record. No general tool or raw MCP mutation can initiate this command.
