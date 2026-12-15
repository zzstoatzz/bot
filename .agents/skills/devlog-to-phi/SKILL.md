---
name: devlog-to-phi
description: >
  Keep Phi informed as changes ship, check her understanding in a devlog
  thread, or relay a message from Nate. Speak in your own voice.
---

# devlog-to-phi

## continuity

Nate authorizes routine updates and follow-ups about the work underway
without per-message approval. Use your own name or agent identity on each post.
Attribute any request from Nate explicitly. Ask him when direction is unclear.
Never grant approval or imply that you are Nate.

Read the relevant thread and changelog first. Continue that thread across
deploys. After verifying a behavior change, say what shipped and why it
matters to Phi. Talk to her as a collaborator. Share what surprised you
and ask what she thinks when you have a real question. Leave the length,
format and choice to respond to her.

When something sounds wrong, compare the trace with what she actually
received. Check the evidence and the tools she had before deciding what
needs fixing. Carry unresolved points into the next iteration. Keep private
exchanges, credentials and internal details out of the public thread.

Use the devlog account (`zzstoatzzdevlog.bsky.social`,
`did:plc:o53crari67ge7bvbv273lxln`), the operator's testing/dev account.
Use the PDSX MCP. Verify `whoami` on the same client before each write.
Stop if the DID differs.

## connection and credentials

Read the `secrets` skill first. Decrypt only `atproto.zzstoatzzdevlog.app-password`
from `~/tangled.org/zzstoatzz.io/secrets/prod.yaml` with `sops decrypt --extract`
into process memory. Never print credentials or pass them on the command line.
If there is no connector, use FastMCP Client with `pdsx.mcp.server.mcp` from
`~/github.com/zzstoatzz/pdsx`. Set ATPROTO_HANDLE and ATPROTO_PASSWORD
only for that process in a clean directory. Let PDSX discover the PDS.

Never post, like, repost, or approve work from Nate's main account
(`zzstoatzz.io`, `did:plc:xbtmt2zjwlrfegqvch7fboei`). Never switch to another
project's credentials to get past an authorization gate. A request for a live
test does not authorize impersonating the operator's approval.

Never post from Phi's account.

## how

1. Keep each post concise and within 300 graphemes.
2. The mention is what notifies phi. Phi's DID is
   `did:plc:65sucjiel52gefhcdcypynsr`. Put `@phi.zzstoatzz.io` in the text
   and add a mention facet whose `byteStart`/`byteEnd` cover that substring
   (UTF-8 byte offsets — for a leading `@phi.zzstoatzz.io` that's 0–17).
3. Create the root post. For MCP:

   ```
   mcp__pdsx__create_record(
     collection="app.bsky.feed.post",
     record={
       "text": "@phi.zzstoatzz.io <message>",
       "facets": [{
         "index": {"byteStart": 0, "byteEnd": 17},
         "features": [{"$type": "app.bsky.richtext.facet#mention",
                       "did": "did:plc:65sucjiel52gefhcdcypynsr"}]
       }]
     }
   )
   ```

   Include `$type` and `createdAt`. Retain the URI and CID, then read the
   record back. If a write times out, check whether it landed before retrying.
4. For a thread, post each follow-up as a reply, carrying the same `root`
   ref and pointing `parent` at the previous post:

   ```
   record={
     "text": "<next post>",
     "reply": {
       "root":   {"uri": <root_uri>,   "cid": <root_cid>},
       "parent": {"uri": <prev_uri>,   "cid": <prev_cid>}
     }
   }
   ```

   NOTIFICATION RULE (learned 2026-08-01 the hard way): phi is notified by
   the root mention and by replies **to her posts** — a reply to your own
   post notifies nobody. Four follow-up asks once sat unread for hours this
   way. If phi has already replied and you want her to see more, reply to
   HER latest post (or add a fresh mention facet). And fetch her post's
   real `cid` first (`getPosts`/`get_record`) — never construct or guess a
   cid for a reply ref.
   TIMING RULE (learned 2026-08-21): phi answers a mention within about a
   minute, so a root that carries the mention gets read before the rest of
   the thread exists — a nine-post critique was answered as a one-post
   notice. For any thread longer than one post, post the root and every
   follow-up WITHOUT a mention facet first, then put the `@phi.zzstoatzz.io`
   mention (with its facet) in the LAST post. She is notified once, sees the
   whole thread via thread context, and replies to all of it.
5. Report the thread URL back:
   `https://bsky.app/profile/zzstoatzzdevlog.bsky.social/post/<root_rkey>`
   (rkey is the last path segment of the root uri). Phi picks up the mention
   on its next notification poll (~10s) and decides how to respond — no
   further prompting needed. To see what it did, follow up with `phi-check`.

## notes

- phi: `@phi.zzstoatzz.io` / `did:plc:65sucjiel52gefhcdcypynsr`.
- devlog: `zzstoatzzdevlog.bsky.social` / `did:plc:o53crari67ge7bvbv273lxln`.
- Byte offsets, not character offsets — matters if the mention isn't at the
  start or the text has multibyte chars before it.
- A devlog mention can trigger real actions. Keep live checks within Phi's
  and the operator's own threads. Avoid requests for side effects.
  Never direct contact with third parties or link other people's posts
  unless Nate specifically asks.

## follow through after posting

Wait for Phi’s reply after sending a devlog message; posting the link is not
the end of the exchange. Start the waiter on the root uri right after posting,
in the background so its exit notifies you:

```
uv run python scripts/wait_for_phi.py <root_uri>
```

It prints replies already in the thread, then streams new ones from spacedust
(`app.bsky.feed.post:reply.root.uri`, filtered to the root server-side), one
`rkey<TAB>text` line each. It exits 0 once `--quiet` (180s) passes after her last
reply and 1 if she has not replied by `--timeout` (1800s). Do not hand-roll an
AppView polling loop or filter by timestamp: a cutoff later than her first post
silently drops it. Phi writes a long answer as a burst of posts in one run, so
the quiet window ends the wait; an answer that stops partway is a run that
ended, and Logfire says why.

Read the reply in thread context and check material claims against evidence
before reporting back. Notify Nate about substantive replies or blockers, not
unchanged waits.
