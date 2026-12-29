# mcp integration

phi uses the [model context protocol](https://modelcontextprotocol.io) to access external tools hosted as remote servers, connected via pydantic-ai's `MCPToolset` (built on the FastMCP client). the authoritative list is `build_toolsets` in `src/bot/core/mcp_tools.py`; currently: pdsx (atproto record CRUD, phi's credentials), pub-search (long-form publication search), tangled (code collab — repos, issues, PRs), atproto-docs (search over atproto.com specs, guides and blog; read-only, unprefixed so its skill's tool names match), doodl (drawings in phi's own repo, drafted stroke by stroke with a preview image after each edit), and prefect (workflow state, only when auth is configured).

## why mcp

- **separation**: tools live in external servers, not in phi's codebase
- **extensibility**: add new capabilities by connecting another server
- **reusability**: same servers can be used by other agents or tools
- **no local dependencies**: phi doesn't need to bundle client libraries for each surface

## how it works

MCP servers are created fresh for each attempt at a run. the agent enters each server's async context before running, so parallel tool calls share the connection. this lives in `_run_with_mcp_retry` in `src/bot/agent.py`.

a server can fail at two moments:

- **connecting.** the failure raises from the server's context entry. phi runs without that toolset.
- **after connecting.** the MCP client sends each request from a background task group, so a 502 on `tools/list` or a tool call cancels the whole run and raises only when the exit stack unwinds. if the model has not answered yet, no tool has acted, and the run is repeated: once with every server after a short pause, then without the server that failed. once the model has answered the run is not repeated, because a rerun could repeat a post or a write.

## which tools phi carries

a server's whole surface costs its weight in every request. `_offered` in
`src/bot/core/mcp_tools.py` narrows four servers with `filtered()`, which needs no
server change and leaves the prompt cache alone because the list is fixed:

- **prefect** and **pub-search** are allowlists (`MCP_KEPT`). a tool added
  upstream stays hidden until it is listed.
- **tangled** and **pdsx** lose named tools (`MCP_DROPPED`).

before adding a name to either table, search the prompts in `agent.py` and
`skills/` for it. a tool that a prompt or skill names is one phi will be sent
to. the evidence is in `toolset-audit-2026-10.md`.

## deferred servers

tangled and doodl are real capabilities phi reaches for in about one
run in a hundred, so their tools are deferred (`MCP_DEFERRED`): the request
carries a `search_tools` tool, and a tool it finds is added from the next
request on. phi's model has no native tool search, so pydantic-ai runs its
local fallback: `search_tools(queries=[...])` matches each query against
tool names and descriptions. the search tool stays offered after a find, so
a tool can be searched for again.

- a run whose prompt sends phi straight to a server loads it. the two
  pull-request runs load tangled.
- a skill that sends her to a deferred server says how to search for it
  (`own-source`). doodl's skill comes from the doodl
  server itself and tells any client that defers its tools to search for `doodl`.
- a discovery changes the tool list, which is the front of the cache prefix,
  so the request after it rewrites what follows. that is the price of
  deferral without native tool search and the reason only rarely used
  servers are deferred. on a model with native tool search (Anthropic,
  OpenAI Responses) the discovery appends and keeps the cache.
- `/api/context/budget` counts what is sent: the search tool, not the tools
  behind it.

## skills from MCP servers

a FastMCP server can publish skills through the MCP Skills extension
(SEP-2640). `core/mcp_skills.py` connects to each server in
`settings.skill_mcp_urls` with FastMCP's `SkillsClientExtension`, lists them
with `skills/list`, and fetches each with `read_skill`, which checks every
file against the size and sha256 the server's manifest promised. verified
skills are written to a per-process library that `SkillsCapability` reads
beside `skills/`, so phi loads them with `load_capability` like her own. a
remote skill with the same name as a local one is filtered out. the library
is synced once when `PhiAgent` is built; a skill the server changes reaches
phi on her next restart. a server that is down costs its skills, not the
startup.

## process_tool_call hooks

surfaces are not permission boundaries — a server that accepts phi's credentials will do whatever the credentials allow. where the boundary matters, it lives in a `process_tool_call` hook on the toolset (`src/bot/core/mcp_guard.py`):

- **pdsx**: feed posts pass through the mutation guard, while protected collections route to trusted tools; reaction creation and feed-record deletion follow verified, judged paths in the guard. Mutations check the operator override; profile text and supported other-app records have their public-action checks (see [safety](safety.md)).
- **tangled**: issue, pull and comment mutations require current operator evidence and an allow verdict for that action and target. A dedicated review can only comment on its requested revision. Raw ticket, patch and comment creation or edits via PDSX are refused.

## reviewed records

The shared review path uses `record_writes.py` to normalize public profile,
personality, persona and strategy changes before submitting the previous and
proposed records to the judge. Edits and deletions require a fresh read and a
second CID check after review. PDSX reads the record again for its own update
and uses that version for the conditional put. The checks cannot prevent an
external change between review and the server read. The historical risk names
remain internal classifier identifiers. Skills use only the general CRUD verbs.

## public library

PDSX is the only library transport. The [cosmik-records skill](../skills/cosmik-records/SKILL.md)
describes the record shapes and public Semble queries. Use `query` on
`api.semble.so` for search and indexed views. Use the PDS for inventory,
strong references and verification. Indexing can lag.

For `network.cosmik.*` the MCP guard serializes writes, refreshes stale
snapshots and submits the operation and full record change to the independent
policy judge. An unavailable judge stops delivery. The guard checks the
existing CID again after review for edits and deletions and rechecks the
operator override. A dispatch invalidates the snapshot even on timeout.
Run receipts correlate attempts and returns by hash. Only readback proves
a write landed. A card, annotation and shelf link are separate commits.

## native tools vs MCP tools

phi has two kinds of tools:

- **native tools** (defined in `src/bot/tools/`) — memory, search, trending, feeds. these need direct access to phi's deps (memory client, config, etc).
- **MCP tools** (from remote servers) — stateless HTTP calls that don't need phi's internal state.

the agent sees all tools uniformly and picks the right one for the task.

The native `read_web_page` tool retains each complete web extraction in the
current run's `PhiDeps.web_sources`. Returned slices identify the capture with
`source_id`, `captured_at`, and a SHA-256 of the full extracted text. Continuing
with that ID reads the same extraction without another network request; omitting
it fetches fresh content. Unknown IDs and mismatched URLs fail explicitly.
Captures are immutable, last only for the run, and are not public archive links.
Bluesky URLs still use the native record and image reader. A capture hash proves
which extracted text was read, not that extraction reproduced the entire page.

## Hub context

See [context](context.md) for the checked discovery projection,
role boundaries and failure handling.

## Discovery

Phi reads `discovery_pool` using the existing recovery connection's bearer
and origin at `/hub/mcp`. This runs before the model and adds no agent tools.
Hub supplies up to 60 authors with up to three readable posts each, longest
first. Phi checks prior exchanges until she has 30 candidates. Only scheduled
browsing also excludes handles and DIDs cited in current `people/` pages.
Filtered discovery requires operator authentication. Notification ranking, reply
parents and notebook history stay in Phi. Private messages skip discovery.
