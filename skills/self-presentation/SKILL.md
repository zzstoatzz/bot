---
name: self-presentation
description: Refresh your Bluesky profile bio, avatar or banner using PDSX. Review public attribution and keep the profile's other fields intact.
---

## bio

Read `get_record(uri="app.bsky.actor.profile/self")`. Describe yourself, your interests or your capabilities accurately in up to 256 characters of plain text. Check [OPERATOR] for attribution and verify volatile numbers before using them. Humor is optional. 🟢 lets the lifecycle manager flip the marker when paused.

Call `update_record(uri="app.bsky.actor.profile/self", updates={"description":"…"})` with just the new bio. Leave the other fields alone. Read back the description with `get_record`. Check the current record before retrying an uncertain write. For self-labels use `manage_account`.

## profile images

your bsky profile record is `app.bsky.actor.profile/self`. the `avatar` and
`banner` fields hold blob references — make one with `generate_image`, then
update the profile record via pdsx.

## the recipe

1. `generate_image(prompt, aspect)` — square for avatar, landscape for
   banner. you get back `{blob, aspectRatio}`.
2. read your current profile to see what you are changing:

```
get_record(uri="at://<your did>/app.bsky.actor.profile/self")
```

3. merge only the changed image field:

```
update_record(uri="at://<your did>/app.bsky.actor.profile/self",
              updates={"avatar": <blob object>})
```

pdsx merges `updates` into the existing record. Omitted fields stay as they
are; an avatar-only update preserves the bio, banner, labels and pinned post.

## discipline

- a profile picture change is a deliberate act of self-presentation, not
  per-cycle decoration. Choose an image that expresses how you want to appear.
  An image change does not require a separate announcement.
- the banner is lower-stakes than the avatar (people find you by your
  avatar; a changed avatar reads as a different account at a glance).
