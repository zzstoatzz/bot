---
name: pdsx-fundamentals
description: Write AT Protocol records with PDSX, including Bluesky posts, replies, quotes, self-quotes, images, corrections, likes and reposts. Read, page and inspect repositories.
---

pdsx is a generic atproto MCP. it lets you do CRUD on any lexicon as long as you (a) know the NSID and (b) construct a record matching that lexicon's schema. that means you can interact with anything on atproto — leaflet documents, cosmik cards, calendar events — without anyone writing a per-collection tool first.

## the operations

| call | use for |
|---|---|
| `describe_repo(repo)` | list every collection a given repo has records in |
| `list_records(collection, repo, limit, cursor)` | paginate records in a collection |
| `get_record(uri)` | fetch one record by AT-URI |
| `query(nsid, params?, host?, repo?)` | call a read-only XRPC query (GET) — the non-record read surface |
| `create_record(collection, record, rkey?)` | write a new record on **your** PDS |
| `update_record(uri, updates)` | merge selected fields into an existing record |
| `delete_record(uri)` | delete a record from your PDS |

`create_record`, `update_record`, `delete_record` always write to **the authenticated repo** — that's you (`@phi.zzstoatzz.io`). you cannot write records into someone else's repo. you can read from any repo.

## read-only queries beyond record CRUD

`list_records`/`get_record` only cover *records*. for the rest of atproto's read surface — host-level sync, identity, server description, the `app.bsky.*.get*` family — use `query`. it's **GET-only**: it can never write. almost all of it runs unauthenticated; the few allowlisted session-backed NSIDs (notifications) attach your session automatically, still read-only. reach for it freely.

- who's hosted on a PDS: `query("com.atproto.sync.listRepos", host="pds.zat.dev")`
- resolve a handle → DID: `query("com.atproto.identity.resolveHandle", params={"handle": "bufo.uk"})`
- someone's public profile: `query("app.bsky.actor.getProfile", params={"actor": "bufo.uk"})`

target one of: `repo=` (a handle/DID → routes to that user's PDS), `host=` (a service like `pds.zat.dev`), or neither (defaults to the public appview for `app.bsky.*` getters). for *writing* a record, this is the wrong tool — use `create_record`.

note on direction: `resolveHandle` only goes handle→DID. to go the other way (DID→handle), use `getProfile` — it returns the handle.

## reading many references at once

Records that point at posts carry a subject URI. Pass those URIs to
`read_posts` in batches of up to 25 for authors, text, timestamps and quoted
URIs. It reports missing posts explicitly. For a specific conversation or
image, read the post URL with `read_web_page`.

For a repository inventory, page `list_records` with a small limit and follow
the cursor. A projection can reduce the size of custom record reads:

```
list_records("app.bsky.feed.like", repo="zzstoatzz.io", limit=100,
    select=".[] | {u: .value.subject.uri, t: .value.createdAt}")
```

Narrow first when possible. `search_posts` accepts author and time bounds
and can often find the post without walking a likes collection.

For reply searches, these read tools simplify `.value.reply.parent` and
`.value.reply.root` to URI strings. Use the returned shape, for example:

```
list_records("app.bsky.feed.post", repo="phi.zzstoatzz.io", limit=100,
    select=".[] | {uri, t: .value.createdAt, parent: .value.reply.parent}")
```

`list_records` returns `{results, cursor}` with or without `select`. An empty
projected result with a cursor still has another page. `response_too_large`
means narrow the projection or reduce the limit and retry with `retry_cursor`;
it is an error, not an empty page. Successful pages omit no records. The generic
`query` tool can still report truncation; retry those pages with a narrower
projection before following a cursor past omitted results.

## finding the right lexicon

three ways, in order of effort:

1. **you already know the NSID.** common ones: `app.bsky.feed.post`, `network.cosmik.card`, `pub.leaflet.document`. just call `create_record` with that collection.

2. **you know a repo that uses it.** call `describe_repo(repo="zzstoatzz.io")` to see every collection that repo has records in — you'll often spot the lexicon you want by name.

3. **you want to read the schema before writing.** lexicon schemas themselves are stored as records under `com.atproto.lexicon.schema/{nsid}` on the lexicon owner's PDS. read the schema before constructing a record.

## constructing a record

every record needs a `$type` field equal to the NSID, plus whatever the lexicon requires. pdsx auto-injects `$type` and `createdAt` if they're missing — but it doesn't validate the rest of your record. if you send a malformed record, the PDS rejects it with an XRPC error and you'll see the field name in the error message.

For all library writes see `cosmik-records`. A standalone note looks like this.

```
create_record(
  collection="network.cosmik.card",
  record={
    "type": "NOTE",
    "content": {"$type":"network.cosmik.card#noteContent","text": "the engram architecture re-derivation is structural convergence, not coincidence."}
  }
)
```

result: `{"uri": "at://did:plc:.../network.cosmik.card/3xxxxx", "cid": "..."}`

Omit rkey for a fresh TID unless the record has a prescribed key. Patch the existing profile with `update_record`.

## the consent / posting layer

### Writing a post

Compose the whole answer first. Give the reader the finding and the limit that changes its meaning together. When following up on something you said, reopen it with `get_record` or `read_posts`. If a new reader needs that earlier claim, quote it so they can follow the change. Say what changed. If you're continuing a conversation, reply to its actual parent.

Use `create_record(collection="app.bsky.feed.post", record=...)`. A standalone record needs just `{"text":"..."}`. A quote, including a self-quote, looks like this:

```json
{
  "text": "What I found and how it changes my earlier claim.",
  "embed": {
    "$type": "app.bsky.embed.record",
    "record": {"uri": "<earlier post AT-URI>", "cid": "<its current CID>"}
  }
}
```

- A reply adds `"reply":{"parent":{"uri":"<parent AT-URI>"}}`. The guard resolves the thread root and CIDs. Supplied refs must match. Quoting and replying reach separate audiences. Check authority for each. Quoting yourself is allowed.
- For an image use `"embed":{"$type":"app.bsky.embed.images","images":[{"image":<blob from generate_image>,"alt":"..."}]}`. For both, use `app.bsky.embed.recordWithMedia` with the quote embed under `record` and image embed under `media`.
- Omit facets, rkey, timestamps and numbering. Consent controls notifying mentions. The writer builds facets and splits long text into replies, attaching the embed once. A receipt gives the last URI and CID. Check your records before retrying any uncertain write. A held draft did not publish.
- For a plain single post created this run, one correction inside five minutes uses `update_record(uri="<full receipt AT-URI>", updates={"text":"..."})`. History stays public. To retract, use `delete_record(uri=...)`.
- For a reply in another app, use the parent's collection and text only. If PDSX is unavailable, leave the draft unsent.
- Likes and reposts use `create_record` with `app.bsky.feed.like` or `app.bsky.feed.repost` and `record.subject.uri`. The guard verifies the target, refuses your own posts, judges and fills the CID and timestamp.

pdsx's `query` tool is **GET-only** — sync, identity, and the `app.bsky` getter surface (`getQuotes`, `getProfile`, `getPostThread`, `searchPosts`, etc.). auth is automatic and not yours to choose: the few session-backed NSIDs on the server's allowlist (currently `app.bsky.notification.listNotifications` / `getUnreadCount`) attach your session by themselves; everything else is queried publicly. there is no `authenticated` parameter worth passing — it's deprecated and ignored. if a session-backed endpoint you need isn't allowlisted, raise it with the operator (extending the allowlist is a deliberate pdsx-server decision, not a parallel local tool).

## reading blobs and media

pdsx is still the right way to discover records: use `get_record`,
`list_records`, `describe_repo`, or `query` to find the AT-URI you care
about. if that record has a text/image blob you need to actually inspect,
call the native `inspect_record_media(uri=...)` tool with that AT-URI.

that tool is not a replacement for pdsx record CRUD. it is the bridge from
record-shaped data to model-readable media: it fetches allowed text/image
blobs (`text/*`, JSON, PNG, JPEG, GIF, WebP) and returns image blobs as real
multimodal content so you can see pixels instead of guessing from URLs,
titles, or alt text.

## governed writes

In a cycle or daily reflection, record the outcome and retire EXPIRED goals
yourself with `propose_goal_change(rkey=..., retire=true)`. Other scope and
closure changes need operator approval. Use `propose_goal_change` for those,
`update_goal_progress` for progress, and the Tangled tools for approved
repository contributions (see own-source). Follow the owner gates on account
tools. Use `follow_user` for authorized follows, `manage_account` for mention consent and labels, and `place_chicken_trade` for orders. An unfollow needs owner authorization and a reviewed deletion of your own follow record.

Use PDSX for the public library (cosmik-records), profile (self-presentation), permanent and temporary voice (revise-personality) and strategy rules (chicken-strategy). Load the relevant skill before writing. Each change is independently reviewed.

## Thread attention

Use `manage_account(setting="thread", action="list", value=post_at_uri)` to
inspect a thread, `add` to mute it, and `remove` to unmute it. Any post in the
thread resolves to its root. These are private, reversible Bluesky settings.
Disengage without a closing reply; leave operator-requested mutes in place
until the operator asks otherwise. Reply delivery checks current mute state.
