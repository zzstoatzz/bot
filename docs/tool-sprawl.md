# Tool consolidation

Use `/api/abilities` (also `/xrpc/io.zzstoatzz.phi.getAbilities`) for the native
catalogue and `/api/tool-usage` for measured exposure and invocation. The catalogue
is introspected from registered tools; `core/abilities.py` supplies their risks.
Do not maintain a second list of names or tool counts here.

## Already consolidated

- Posts, replies and quotes use guarded PDSX record writes. Composition lives in pdsx-fundamentals.
- Likes/reposts use guarded PDS record writes; the old native tools are gone.
- Cosmik writes use Semble/pdsx with `cosmik-records` guidance.
- Operational requests and receipts use the private operator conversation.
- October 2 filtered 24 MCP tools and deferred Tangled/Lexidraw behind search.
  Pull-review paths load the Tangled tools their prompts explicitly name.

See the [October audit](archive/toolset-audit-2026-10.md#what-landed-2026-10-02) for measured
costs and the exact landed scope. Its opening numbers describe the pre-cut state.

## Current organization and disclosure decisions

Treat agent organization and tool disclosure together: identify the consuming
entry point, skill or block before moving or hiding a capability. MCP construction,
filtering and deferral now live together in `core/mcp_tools.py`; `agent.py` owns
run orchestration, retry boundaries, context assembly and task prompts. This
separation does not change the model's tool surface. Cockpit context previews and
budget assembly live in `core/context_diagnostics.py`, beside token counting,
while the agent retains its public diagnostic methods.

Rare native readers and generators remain deferral candidates. The October 8
refresh covered 538 recorded runs: atlas and persona had no calls, archive had
one and image generation had three. These are measured calls, not evidence of
capability value or completeness of historical use. Phi identified automatic
expiry as persona's distinct purpose and asked to keep it. The atlas now supplies
the standing docket discovery route. A provider routing probe used the production native schemas with execution held
before side effects. Atlas, persona and image requests discovered their hidden
tools with an extra model request. A dated archive request selected `read_archive`
when visible and `search_posts` when hidden. Both are plausible readers; the probe
does not establish equivalent coverage or an end-to-end benefit. The four schemas
cost about 1,970 tokens in the October 8 exact budget. They remain visible rather
than adding routing instructions to compensate for an unproven saving.

Feed reading and following remain together because following determines the
timeline. Feed registration no longer receives a Graze client it does not use.
Graze retains login and listing for the owned-feeds index; obsolete authoring
methods were removed after verifying the October 2 retirement of `manage_feeds`.
Account labels, mention consent and thread mutes remain in `manage_account`, with
separate per-action boundaries. An unused undo or control can still justify its
existence.

Keep one instruction owner per concern: per-tool procedure in its docstring,
workflow guidance in its skill, context meaning in its header, cross-cutting norms
in policy. The independent judge is an enforcement boundary, not redundant prose
to remove merely because the actor also knows the rule.

The [surface map](memory.md) explains intended roles and introduction history.
The [skill/tool principle](skill-or-tool.md) explains when a native wrapper earns
its place. Refresh usage evidence before acting on an old audit recommendation.
