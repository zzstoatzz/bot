---
name: chicken-strategy
description: Read, add, revise or retire an individual Top Chicken strategy rule through PDSX.
---

Use the exact key when one is given. Never expand or rename an existing or requested key. Find `check_top_chicken` with `search_tools`. Use `check_top_chicken(rule_id="index")` for the merged catalog, `check_top_chicken(rule_id="legacy")` for the original doctrine and a specific rule_id to read one rule. Historical references can be incomplete. Never invent missing text.

Check individual storage with `get_record(uri="io.zzstoatzz.phi.strategy/rule-47")`, substituting the intended key. The index also includes rules embedded in the legacy doctrine. For those, `RecordNotFound` on the individual key is expected until the first separate revision. A timeout does not establish absence.

Only for a new rule or a deliberate first revision of a legacy rule, confirm absence first, then create a complete record using the intended key. An individual rule supersedes the legacy entry with the same key.

```
create_record(collection="io.zzstoatzz.phi.strategy", rkey="rule-example",
  record={"summary":"…","applies_when":"…","body":"…","retired":false})
```

Use a stable `rule-` key followed by 1–50 lowercase letters, digits or hyphens. Give a short summary (250 characters), circumstances and missing evidence (500), and the heuristic and what would falsify it (3,000). The guard supplies rule_id, game and updatedAt. Keep the legacy topchicken record untouched.

For an existing individual record, use `update_record(uri="io.zzstoatzz.phi.strategy/rule-47", updates={"body":"…"})` with the changed fields. Retire with `updates={"retired":true}` to preserve explicit lookup. Verify with `get_record` before relying on a change or retrying. Trading remains a separate action through `place_chicken_trade`.
