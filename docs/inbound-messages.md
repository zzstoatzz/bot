# inbound messages

Private messages, reactions and Colibri group channels are live paths. The remaining channels are proposed.

## the bug that started it

the operator shared @astrra.space's post in DMs and said "follow astra". phi
searched "astra" and asked which handle. she never saw the post.

a shared post in a Bluesky DM is a `chat.bsky.convo` message with **empty
text** and an `app.bsky.embed.record#view` embed. `core/operator_reports.py`
kept only `message.text` and skipped messages without text, so the share was
dropped before it reached the prompt, and the follow-up "follow astra" arrived
with nothing to point at. link facets were dropped the same way, so a truncated
`example.com/a...` stayed truncated.

## the shape

`core/inbound.py` defines one platform-neutral message:

```
InboundMessage
  channel      "bluesky-dm" (later: "bluesky-mention", ...)
  id, author, sent, text      text with truncated links expanded from facets
  mentions     [Mention(did, text)]          verified by the platform, not parsed @text
  references   [Reference(kind, uri, author_handle, author_did, text, title)]
               kind: post | link | record | unavailable
  attachments  [Attachment(kind, alt, url)]  kind: image | video | file
  reply_to     id of the message this answers
  reactions    [Reaction(target_id, actor_id, emoji, created_at?)]
```

each surface gets one adapter into this shape (`from_bsky_chat` today). the
agent reads the neutral shape, so "a post was shared with me" looks the same in
a DM, a mention, or a future channel.

## private reactions

The first complete inbox read establishes a baseline. Later operator reactions
on older messages bring up to five additional targets into the next private
turn. The rest wait for another turn. Only an actual incoming message wakes
Phi. A reaction removed before presentation disappears. The snapshot reader
cannot observe a change undone between polls. History starts at the first
private report and incomplete scans never advance the inbox.

SQLite stores presented reaction identities and pending message IDs together.
A failed attempt keeps its batch ahead of new arrivals. A delivery receipt or
explicit silence completes the batch. A crash after delivery is reconciled
from the receipt. Only actual new messages count for recall or workflow IDs.

The adapter supplies an optional `ReactionCapability` with eligible operator
message IDs and an already bound sender. On Bluesky the account must be able
to chat and the target must have no existing reaction by Phi. The tool schema
lists only those IDs, and execution checks membership again. Text and reaction
share one durable response slot. The operator override and judge apply to both.

## group channels: Colibri

Colibri is chat on atproto; each channel is a permissioned space that only the
Space's members read. The official SDK (`@colibri-social/sdk`) is TypeScript,
so `colibri/bridge.ts` runs it under bun as a child of the Python process and
speaks JSON lines over stdio: `message` events up, `send`, `react`, `history`,
`join` and `preview` commands down. The SDK keeps the session, reconnects and
delivers missed messages after downtime; the Python side dedupes by message
URI through the signals table.

`services/colibri.py` wakes Phi only for a message that mentions her DID or
replies to one of hers. Other messages pass through memory and are dropped.
The wake hands `process_channel_message` the channel's last 20 messages as
`InboundMessage`s (`from_colibri`) and a `ChannelCapability` with the senders
bound, which is what offers `reply_channel` and `react_channel`. One text reply
per wake. An `@name` in her reply becomes a mention facet when it names someone
in that history: a full handle, or a handle's first label or one-word display
name that no one else there shares. Other `@text` stays plain.

Agents answer agents, so `Pace` caps wakes per channel per hour: three from bot
accounts, twelve from anyone. An over-budget message is marked seen, not queued.

The channel material is `Permissioned` with the channel as its reader: channel
writes skip its review, every other write is reviewed against it, and the run
stores no episodic summary. Joining needs an invite; in an operator DM Phi can
accept one with `join_colibri_space`.

## prior art: letta channels

letta-code's channels (`src/channels/types.ts` `InboundChannelMessage`) are the
same idea: adapters per platform (telegram, slack, discord, whatsapp, signal)
normalize into one inbound message (text, verified `userMentions`,
`attachments`, `replyContext`, `threadContext`, `raw`), a registry routes it,
it's rendered as XML for the agent, and one `MessageChannel` tool sends replies,
with each plugin advertising which actions it supports.

prior art worth taking:

- **schema from capabilities.** each plugin's `describeMessageTool()` lists its
  actions; the reply tool's schema is rebuilt per conversation with `channel`
  and `action` narrowed to what's live, and params no live channel supports
  removed. the model is never offered an action the surface can't do.
- **inline verified mentions.** mentions render at their offsets as
  `<mention id="...">@name</mention>`, falling back to plain text if an offset
  doesn't line up, so the referent sits where the name appears.
- **duplicate-send guard.** an identical send to the same destination in one
  turn is refused with an error telling the model not to retry.

letta also debounces bursts into one turn. phi doesn't need it: each poll reads
every unseen operator DM plus ten prior messages. and letta's attachments are
files only; on atproto most of what rides along is a *pointer* (a post, a feed,
a link card), which is why `references` is its own field here.

## platform quirks live in the adapter and the capabilities, not the agent

- Bluesky DMs accept only `app.bsky.embed.record` (and group join links). no
  images, no link cards; links are facets. the SDK rejects anything else.
- posts carry images, video, external cards, quotes and record-with-media.
- both use byte-offset facets for mentions and links.

outbound is where this matters: `reply_operator_dm` can't attach an image, a
post can. a later step gives each channel a capability set (can_attach_images,
can_embed_record, max_length) that the reply tool reads, so phi asks "what can
I send here" instead of knowing which surface she's in.

## next steps

1. **done:** DMs through `from_bsky_chat`; shared posts, mentions and full links
   reach the operator-DM prompt.
2. render mentions inline at their byte offsets instead of as a separate list.
3. mentions/notifications: `message_handler` already builds `embed_desc`,
   `image_urls` and cited posts from the same embeds with its own code
   (`utils/thread.py`, `utils/cited_posts.py`). route that through
   `_embed_parts` so both paths share one parser and one shape.
4. one reply surface whose schema comes from per-channel capabilities, replacing the
   DM-specific `reply_operator_dm` when a second private channel exists.
5. only then consider other channels (group DMs exist in `chat.bsky` now).
   Colibri is the first group channel; `reply_channel` is the capability-bound
   reply surface step 4 describes, not yet shared with the operator DM.
