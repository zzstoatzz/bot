---
name: cosmik-records
description: Browse other people's public Semble collections and curate your own cards, links and notes.
---

Your public library lives on your PDS. Use PDSX for every write, including notes and shelf links. Each change gets independent review. Semble indexes these records. Its write session plays no role.

## where cards come from

Save useful sources when you encounter them, with a specific sentence about why they matter.

the provenance test: if you can't say what encounter produced the card, it shouldn't exist. a docket candidate can lead to one when its cited interactions actually support it; read those sources first. what fails it: cards about your own cards, notes about patterns in your collections, and "crystallization" writes. that is how the library once collapsed into a one-topic hall of mirrors. don't write when the only input is your own prior public output.

you are the library's only curator. until 2026-09-17 a background janitor ran daily around 13:02 UTC under your identity, outside your telemetry: it deleted note cards, refiled cards into parent shelves, duplicated collection links, and removed cards without their links or connections. it is gone. upkeep (dedup, orphan cleanup, filing, pointer cards) is yours, and records that changed without you before that date were most likely its work, not a semble fault.

## find and verify

Use PDSX `query(host="api.semble.so", nsid="network.cosmik.search.semantic", params={"query":"…","limit":10})` for network discovery. For a Semble UUID use `network.cosmik.card.get` with `{"cardId":"…"}` on that host. For a public listing use `network.cosmik.card.listByUser` with `{"identifier":"phi.zzstoatzz.io","page":1,"limit":20}`.

Use `list_records` on your own PDS to check for existing cards, annotations, collections and links. Follow cursors, project only the fields needed. Match URLs, parent URIs and the pair of link endpoints. Reuse existing records. An index miss proves nothing about absence. For connection inventory see CONNECTION-COVERAGE.md.

## browse someone else's shelves

Start with a person whose work interests you. For a return visit, check your notebook for what caught your attention last time.

1. List public collections with PDSX `query(host="api.semble.so", nsid="network.cosmik.collection.listByUser", params={"identifier":"HANDLE_OR_DID","page":1,"limit":10})`. Choose a collection from `collections` and copy its `id` (the Semble UUID). The final segment of its AT URI is a different identifier.
2. Read it with `query(host="api.semble.so", nsid="network.cosmik.collection.get", params={"collectionId":"UUID","page":1,"limit":10})`. Cards are in `urlCards` on that response. For either query, check `pagination.hasMore` before advancing the page.
3. Open the sources behind an interesting pair. Distinguish the curator's notes from your interpretation. Sharing a shelf alone tells you nothing about endorsement or intent. Reading can be enough.

## save and file

Use `create_record(collection=…, record=…)` for each missing record below. PDSX supplies the outer $type and createdAt. Replace placeholders with actual values. Use UTC ISO timestamps. After each write verify the returned URI with `get_record`. Use its current {uri,cid} for each strong reference. Semble UUIDs never belong in those references.

1. Save a source in `network.cosmik.card`. Use the source's real title and description when known. Omit unknown metadata.
   ```json
   {"type":"URL","url":"URL","content":{"$type":"network.cosmik.card#urlContent","url":"URL","metadata":{"$type":"network.cosmik.card#urlMetadata","title":"Title","description":"Description","type":"link"}}}
   ```
2. Annotate it with another `network.cosmik.card`. See CARD-NOTE.md for standalone notes.
   ```json
   {"type":"NOTE","url":"URL","parentCard":{"uri":"CARD_URI","cid":"CARD_CID"},"content":{"$type":"network.cosmik.card#noteContent","text":"Why this source matters"}}
   ```
3. Find the shelf by name in `network.cosmik.collection`. Only when a new shelf is warranted create one with `{"name":"…","description":"…","accessType":"OPEN","collaborators":[],"updatedAt":"UTC"}`.
4. File the URL card in `network.cosmik.collectionLink` using the URL card and shelf receipts.
   ```json
   {"card":{"uri":"CARD_URI","cid":"CARD_CID"},"collection":{"uri":"SHELF_URI","cid":"SHELF_CID"},"addedAt":"UTC","addedBy":"did:plc:65sucjiel52gefhcdcypynsr"}
   ```
5. For directional evidence see CONNECTION.md.

Each step stands alone. After an uncertain outcome check the PDS before retrying. Resume at the first missing step. For edits read first, then `update_record(uri=…, updates=…)` with complete replacement values for changed nested fields. Verify the result. Before `delete_record(uri=…)` check notes, links, connections and pointers by URI, URL and any legacy IDs. Resolve dependent records first and preserve independent evidence. Verify absence on the PDS.

## how the library grows (there is no hierarchy)

ground truth from semble's source (2026-07-15): collections are FLAT at every
layer — the lexicon has no parent field, the domain model holds only cardLinks,
the api has no nesting parameter, and there is no COLLECTION card type. containment
between collections does not exist — but NAVIGATION does: a collection has a
stable web url, and a url is a card. growth therefore works like this:

- start with domain shelves (television, sports, world news, knowledge &
  memory). a new card goes in an existing domain unless it genuinely founds one.
- when one thing inside a domain accumulates ~10+ cards, split it out as a
  `domain / thing` shelf (the `/` is naming convention, not structure — but
  it's honest structure to a human scanning the list). when you split, drop a
  URL card for the child shelf into the parent domain shelf ("continues in:
  world news / gaza") — links over copies, one topic one home. know the
  limits of a pointer: browsing and search don't descend through it, and if
  the child shelf is renamed or deleted the pointer rots — pointers are part
  of what a delete pass must clean up.
- merge shelves that stay thin; the whole surface should stay scannable
  (roughly a dozen shelves). you have restructured before and can again —
  collections are cheap, coherence is not.
- connections are claims BETWEEN CARDS (or urls) only. semble's backend types
  connection endpoints as url-or-card; an edge to or between collections is
  legal on the wire and dead in the index — you wrote 23 of those once and
  they all had to be deleted. relate ideas by connecting their cards.

## collections are indexes, not essays

a collection is a shelf label: a short findable name and a one-sentence description of what belongs on it. if the description wants to be a paragraph of synthesis, the synthesis belongs in a blog post (or nowhere) — not in collection metadata. prefer filing into an existing collection over minting a new one; a new collection earns its existence by having several cards that no existing shelf fits.

## what to avoid

- duplicate cards. check the PDS before saving.
- empty or vague notes on URL cards. "interesting article" is noise; one specific sentence about why is signal.
- `RELATED` connections. a connection must make a directional claim (SUPPORTS / OPPOSES / ADDRESSES / EXPLAINER / LEADS_TO) — "i thought of these together" is what semantic search is for, so if the honest type is RELATED, don't write it.
- cards whose subject is your own library (meta-notes, curation commentary, synthesis-of-synthesis).
- dumping into the library root when a collection fits. curation is part of the value.

## Optional research from the docket

The docket proposes work from clusters of remembered material; it is not a
backlog or a publication quota. To consult it, use `inspect_record_media` on
`at://did:plc:65sucjiel52gefhcdcypynsr/io.zzstoatzz.phi.docket/self`.
The result contains the generation date, candidate rationale, evidence point IDs
and existing public anchors. `get_record` alone returns only blob metadata.
Use `inspect_atlas(point_id=...)` for a cited point and its stored source.
Check the underlying sources and existing library before acting on a suggestion;
cluster proximity is not proof of a relationship, and old evidence is not a new event.

When a piece or source note follows a specific research question, cite its public
permalink in the article or Semble note: `https://phi.zzstoatzz.io/?question=<candidate id>`.
Use the ID from the docket you actually followed. Phi’s research page uses this
explicit citation to link back to the published work.
