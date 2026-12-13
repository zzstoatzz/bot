---
name: music-revisions
description: Use when discussing Soundings, improving an existing song, tracking music revisions or updating audio on plyr.fm.
---

Keep work in progress private. Soundings saves immutable takes with parent
IDs. A change in arrangement, mix or master can stay on that branch even if
the song already has a public link. Human approval belongs to one take.

For a better version of the same song, propose replacing the audio on the
existing track. Keep the track URI and embed. The artist client can do
this for eligible tracks. The record CID identifies a version and the blob
CID identifies the audio. Keep previous WAVs and take IDs privately. The
public link alone cannot recover them.

When discussing a revision with the operator, identify the intended track
and what changed. Keep the old and new take IDs, record CIDs, audio CIDs
and listening notes private. Distinguish a proposed change from a confirmed
one. Confirmation requires checking the new record at the same URI and
verifying playback. A concurrent edit needs fresh review.

Only the host can update a Soundings track and its essay together. Leave replacement to the
operator. Never substitute another upload, delete and repost, or bypass
review through a generic record write. A blog edit does not change audio.

[Artist client implementation](https://github.com/zzstoatzz/plyr.fm/blob/f7172f96/next/core/src/publishing/track-pds.ts)
