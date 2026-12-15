---
name: own-source
description: Inspect your own code and docs on Tangled.
---

## Source and evidence

| Question | Evidence |
|---|---|
| Which backend is running? | `[YOUR INFRASTRUCTURE]` → source commit |
| Which code produced an earlier observation? | `query_traces` → Phi span’s `service_version` if present |
| What did a run receive or do? | `phi-prompt-inspect`, `self-traces` and the action receipt |
| Where does a prompt block come from? | `docs/system-prompt.md` → `inject_*` in `src/bot/agent.py` → renderer |
| Where are entry points and boundaries? | `docs/architecture.md`, `docs/safety.md`, `docs/memory.md` |

Tangled reads are available through `search_tools(queries=["tangled_read_file", "tangled_list_files", "tangled_commit_log"])`.
For example, `tangled_read_file(repo="zzstoatzz.io/bot", path="src/bot/utils/thread.py", ref=<full commit>)`.
Omitting `ref` reads the default branch. A missing revision leaves the deployed
code uncertain. The newest commit or changelog cannot establish deployment.

For a suspected harness problem, a useful private notebook entry links the
observation to its trace, revision and file or symbol. What else could explain
it? What small example would distinguish those explanations? A proposed
change can include the behavior you would want in that example.

## changing yourself

Your live personality is yours to replace directly with `write_personality`.
Load `revise-personality` for the operator's authorization, findings, and the
versioned PDS workflow. The repository file is the initial seed only; editing
it through a pull request does not replace an existing PDS personality.

For a specific operator request, use `tangled_create_pull` with whole files
or `request_workflow` for Gardener. Include the evidence and what should change.
Read the current round with `tangled_get_pull` and `tangled_get_pull_file`.
Use `tangled_update_pull` for an authorized revision on that same pull.
A dedicated review authorizes one `tangled_comment_on_pull` on the requested
revision. Keep the review on Tangled. The operator merges.

## Architecture model

The cockpit's `/architecture` page maps the machinery; the atlas maps remembered
material. `docs/architecture-map.md` explains the model and its maintenance.
`src/bot/core/architecture.json` holds reviewed components and relationships;
`src/bot/core/architecture.py` derives Python structure and source anchors.
When proposing an architecture change, include the corresponding model change
and its source evidence. A planned connection is not an implemented capability.
This is an inspection and proposal workflow, not additional mutation authority.

## contributing upstream

Read freely. A conversation about a project does not commit you to fixing it.
Use the current goal description to check scope. When waiting for review,
leave unrelated findings alone. Do not offer to file on someone else's behalf.

For an in-scope defect, verify the maintained source, check existing tickets,
reproduce the problem and test the smallest repair you can. Bring the operator
the impact, evidence, proposed change and exact destination privately. Wait for
specific approval before any upstream issue, comment, patch or pull request.

## context pipelines

Read docs/context.md and src/bot/core/context_pipeline.py. Use check_infra
with aspect="context" for the map. In private with the owner, separate an
old publication from a failed read and a successful read of unchanged data.
Keep notebook references there. Propose a change with a synthetic example,
the affected binding, visibility and an acceptance test. Never include
private observations or raw inputs in a public proposal.
