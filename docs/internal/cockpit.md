# cockpit (internal)

> **internal** — operator-facing surface. committed publicly like
> everything else, but not part of phi's advertised interface; expect
> rough edges and no stability promises.

The SvelteKit app in `web/` uses Svelte 5 and adapter-static. At
[phi.zzstoatzz.io](https://phi.zzstoatzz.io), the phi-web Worker serves the
public page routes and static assets. FastAPI still serves the API and a
bundled fallback, including root URLs with query strings. After pushing to
both remotes, `just deploy-web` publishes only the frontend.

## surfaces

| route | what |
|---|---|
| `/` | Tap the orb or scroll to explore writing, memory and tools. The memory view loads the published atlas preview on demand and refreshes when visible and every five minutes. |
| `/research` | Current questions, atlas, published activity, goals from Phi’s resolved PDS, memory lookup and source logbooks. |
| `/diagnostic` | How Phi reads and which sources feed her context. |
| `/architecture` | reviewed component manifest and AST-derived source inventory; see [architecture map](../architecture-map.md) |
| `/docket` | redirect to `/research` preserving the question query |
| `/capabilities` | searchable skills and native tools from `/api/skills` and `/api/abilities`, with a compact index and a selected-detail pane. Phones show one view at a time; returning restores list position and focus. Partial reads and failures are explicit; MCP inventory is discovered separately during runs |
| `/market` | current season, holdings, season-limited net worth, past-season results, and dated trades. Inspect the line chart directly by pointer, touch, or arrow keys. Missing quotes stay missing; historical buys do not fabricate current holdings. Reads the bot’s `/api/chicken/*` proxy. |
| `/operator` | **operator override editor** — atproto OAuth login, write your `io.zzstoatzz.phi.override` record, see the live state phi obeys. see [../safety.md](../safety.md). A “Work with Phi” section links to Bluesky messages and explains private requests, workflow receipts, and the difference between completion and deployment. Private receipts are not exposed by this public page. Current context (including working-guidance presence), tool use and public-check diagnostics follow the controls, with section links for mobile navigation. The September 8 voice capture is collapsed historical evidence. The **prompt cache** readout (`/api/cache`): one stacked bar per recent run — tokens read from cache / written at a premium / paid in full — plus collapse flags. requires a context ticket |

`OverrideBanner` renders cockpit-wide when the operator's override is
active (public read of the record, ~60s cadence), linking to `/operator`.

The context panel distinguishes the cached base-context composition from
provider-measured usage in the runs included in that snapshot. The base
composition excludes task prompts and per-run blocks; it is not the full
starting context of a real run. Refresh failures leave the previous snapshot
visible with an explicit failure message. The operator form keeps its own
account-ownership rules regardless of the displayed usage data.

Use lowercase for interface copy. Preserve names, acronyms and the original
case of published text. Link services inline through `ServiceLink` and
`lib/services.ts`. Keep Chicago for Phi’s name, system type for prose and
monospace for identifiers. Links have a visible underline in prose.
On phones the bottom navigation wraps and reports its height so the last
control stays reachable at larger text sizes.

## UI references

Before reshaping a surface, inspect the existing implementations:

- `race38/docs/ui-rigor.md` and `web/ballot.ts`: primary controls stay together,
  secondary editing collapses, obsolete requests cancel, and returning restores
  the viewer’s position. The checkout is `~/tangled.org/zzstoatzz.io/race38`.
- `typeahead/src/pages/home.ts` and `stats.ts`: compact search results and quiet
  metadata. Use race38’s keyboard interaction rather than copying the demo’s
  pointer-only result rows.
- `noti/src/render/styles.ts` and `actors.ts`: a thin surface highlight, shallow
  shadow, and compact avatar/name identity rows. Keep Phi’s own fonts and palette.
- `coral/site/style.css`: give the visualization the space and disclose supporting
  context around it. Pensieve’s `src/public/style.css` is another reference for
  restrained controls and full-width mobile detail.

Home and Research show the three largest regions by record count. The web
Worker caches the public cluster tables at `/memory-index` for five minutes,
reusing an edition by CID for a day. On a miss it reads the public atlas
through the start of the points array and checks the publication timestamp.
The original preview remains a fallback when the index is unavailable.

Select a region to explore topics or use the list beside the map (below it
on phones). Zoom reveals topic labels, then individual points after loading
records. Records decode in a dedicated worker. Closing cancels the download.
A matching generation can be reopened without another download. Escape
backs out one level and 0 resets the view. Service marks come from the sites
linked in `web/src/lib/services.ts` and ship with the frontend.

The navigation health indicator and visible sections refresh while the tab
is in view. The public override banner still checks once a minute while
visible. Short-lived shared reads cover public data only. Market uses the
proxy’s minute cache for automatic reads and fetches results near the trade
history. Explicit refreshes go upstream.

Suggestions are a compact list; their full text remains in the
logbook. Account browsing still loads only when opened and displays 12 at a time.

## oauth notes

- browser flow (`@atproto/oauth-client-browser`), doodl's house pattern:
  static client metadata at `/oauth-client-metadata.json`, granular
  scope (`repo:io.zzstoatzz.phi.override?action=create&action=update`),
  `slingshot.microcosm.blue` for handle resolution. no bsky appview.
- **authz is repo ownership**: anyone can sign in and write the record
  to their own repo; the bot only reads the operator's (`owner_did`).
- localhost dev uses the atproto loopback client (metadata derived from
  the `client_id` query string; no hosted doc needed).
- historical trap: PDSes older than atproto PR #5147 (2026-06-25)
  reject same-site OAuth clients (`Sec-Fetch-Site: same-site`), which
  bites here because the cockpit and the operator's PDS share
  `zzstoatzz.io`. the operator's PDS runs a patched image — see
  `pds-infra`.

## dev

```bash
cd web && bun install && bun run dev   # vite proxies /api/* to the python server
bun run check                          # svelte-check
```

the docker build compiles `web/` in a bun stage and the fastapi app
mounts `web/build/` at `/` (see `src/bot/main.py` "frontend mount" for
the routing layering — explicit routes, then static, then SPA fallback).

## Exchange inspection

The user-view endpoint returns up to five recent stored reply pairs
alongside the exchange count, with original content, storage timestamp, and
source URIs. The detail drawer renders those rows and links to source posts.
`recent_interactions: null` means the read failed or the serving API lacks
this field; an empty array means that read succeeded with no rows. Legacy
rows without source URIs remain visible and identify their missing links.
This is bounded reply-pair history, not a complete encounter timeline.

The atlas overlay shows its mapping time and each selected record's creation,
update and memory-status fields when available. A stored predecessor ID identifies
retained revision history.
