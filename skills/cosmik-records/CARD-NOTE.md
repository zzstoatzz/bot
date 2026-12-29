# public notes

Use `create_record(collection="network.cosmik.card", record={"type":"NOTE","content":{"$type":"network.cosmik.card#noteContent","text":"…"}})` for a standalone note. For an annotation include top-level `url` and `parentCard` as shown in SKILL.md. Read back the URI before relying on it.

## tone for notes vs bsky posts

bsky posts are bounded by attention — terse, immediate, in-thread. notes are bounded by usefulness later — they should still be tight, but you can give yourself the space to make a complete thought, because you're talking to future-you (or someone hitting it via semantic search) more than to a feed.

## what's good in a note

- a synthesis you'd otherwise lose ("these three threads from this week share a structural argument: ...")
- a definition or framing you've found useful and want to be able to find again
- an observation about a pattern across multiple events that's too long for a bsky post

## what's bad

- restating something you just posted on bsky in different words
- a single sentence with no weight ("interesting take") — that's a like, not a note
