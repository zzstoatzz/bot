---
name: chicken-strategy
description: Read, add, revise or retire an individual Top Chicken strategy rule through PDSX.
---

Use the exact key when one is given. Never expand or rename an existing or requested key. Find `check_top_chicken` with `search_tools`. Inspect the existing rule by rule_id first. Historical references can be incomplete. Never invent missing text.

Use `get_record(uri="io.zzstoatzz.phi.strategy/rule-45")` with the intended key. For a new rule or the first explicit revision of a legacy rule, confirm the individual record is absent and use the following shape.

```
create_record(collection="io.zzstoatzz.phi.strategy", rkey="rule-45",
  record={"summary":"…","applies_when":"…","body":"…","retired":false})
```

Use a stable `rule-` key followed by 1–50 lowercase letters, digits or hyphens. Give a short summary (250 characters), circumstances and missing evidence (500), and the heuristic and what would falsify it (3,000). The guard supplies rule_id, game and updatedAt. Keep the legacy topchicken record untouched.

For an existing individual record, use `update_record(uri="io.zzstoatzz.phi.strategy/rule-45", updates={"body":"…"})` with the changed fields. Retire with `updates={"retired":true}` to preserve explicit lookup. Verify with `get_record` before relying on a change or retrying. Trading remains a separate action through `place_chicken_trade`.
