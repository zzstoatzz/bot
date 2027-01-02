# colibri bridge

`bridge.ts` runs Colibri's official bot SDK for Phi. `bot.services.colibri`
starts it with `bun` and talks to it in JSON lines over stdio; see
[inbound messages](../docs/inbound-messages.md#group-channels-colibri).

```sh
bun install
bunx tsc -p .
```

It signs in as `COLIBRI_IDENTIFIER` with `COLIBRI_PASSWORD` and keeps its
session and catch-up state in `COLIBRI_STATE`. Stdout is the protocol; logs go
to stderr.
