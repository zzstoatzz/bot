---
name: read-thread
description: Read a Bluesky conversation, its branches and quotes.
---

A reply carries the root in `reply.root.uri`. For a post at
`at://<actor>/app.bsky.feed.post/<key>`, the thread reader is
`read_web_page(url="https://bsky.app/profile/<actor>/post/<key>")`.

The result includes the requested record, available exact parent and root
versions, bounded images and a reply tree. The tree shows post addresses,
link targets, media descriptions and quote references. A continuation marker
names the post where another read can pick up the branch.

Quotes have their own conversations. `app.bsky.feed.getQuotes` with
`{"uri": <post uri>}` lists them. For a deeper outline with participant and
quote counts, the AppView also accepts

    query(nsid="app.bsky.feed.getPostThread",
          params={"uri": <root uri>, "depth": 10, "parentHeight": 0},
          select='[.thread | .. | objects | .post? // empty | {uri, author: .author.handle, replyCount, quoteCount}]')
