"""Normalize the public record changes Phi authors through PDSX."""

from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from bot.core import chicken_strategy, persona, personality

PROFILE = "app.bsky.actor.profile"
REVIEW_KEYS = {
    PROFILE: "write_bio",
    personality.COLLECTION: "write_personality",
    persona.PERSONA_COLLECTION: "persona",
    chicken_strategy.COLLECTION: "update_chicken_strategy",
}


def _text(fields: dict, key: str, limit: int) -> str:
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{key} requires 1–{limit} characters")
    return value


def normalize(
    collection: str, rkey: str, verb: str, fields: dict, before: dict | None
) -> dict:
    """Accept intent fields only. Stamps and temporary lifetimes belong to the guard."""
    now = datetime.now(UTC)
    fields = dict(fields)
    if fields.pop("$type", collection) != collection:
        raise ValueError("record type must match collection")
    if collection == PROFILE:
        if verb != "update_record" or rkey != "self":
            raise ValueError(
                "update your existing profile at app.bsky.actor.profile/self"
            )
        if not fields or fields.keys() - {
            "description",
            "displayName",
            "avatar",
            "banner",
            "pinnedPost",
        }:
            raise ValueError(
                "patch profile text, images or pinnedPost only. Use manage_account for labels"
            )
        for key in ("description", "displayName"):
            if key in fields and not isinstance(fields[key], str):
                raise ValueError(f"{key} must be text")
        if len(fields.get("description", "")) > 256:
            raise ValueError("bio exceeds 256 characters")
        return fields
    if collection == personality.COLLECTION:
        if verb != "create_record" or rkey or fields.keys() != {"text", "reason"}:
            raise ValueError(
                "append a personality revision with text and reason only, omitting rkey"
            )
        return {
            "text": _text(fields, "text", personality.MAX_CHARS),
            "reason": _text(fields, "reason", 1000),
        }
    if collection == persona.PERSONA_COLLECTION:
        if rkey != persona.PERSONA_RKEY:
            raise ValueError("use the self key for a persona")
        if verb == "delete_record":
            return {}
        days = fields.get("days", 3)
        if type(days) is not int or not 1 <= days <= persona.PERSONA_MAX_DAYS:
            raise ValueError(f"days must be 1–{persona.PERSONA_MAX_DAYS}")
        if fields.keys() - {"text", "days"}:
            raise ValueError("supply persona text and optional days only")
        return {
            "text": _text(fields, "text", persona.PERSONA_MAX_CHARS).strip(),
            "adoptedAt": now.isoformat(),
            "expiresAt": (now + timedelta(days=days)).isoformat(),
        }
    if collection == chicken_strategy.COLLECTION:
        if (
            verb == "delete_record"
            or fields.keys() - chicken_strategy.Heuristic.model_fields.keys()
        ):
            raise ValueError(
                "supply strategy rule fields only. Retire with retired=true"
            )
        if before is not None and before.get("game") != "topchicken":
            raise ValueError("expected a Top Chicken rule")
        if (
            fields.get("rule_id", rkey) != rkey
            or (before or {}).get("rule_id", rkey) != rkey
        ):
            raise ValueError("rule_id must match the record key")
        try:
            rule = chicken_strategy.Heuristic.model_validate(
                {**(before or {}), **fields, "rule_id": rkey}, strict=True
            )
        except ValidationError as exc:
            problem = exc.errors(include_input=False)[0]
            raise ValueError(f"{problem['loc'][0]} {problem['msg']}") from exc
        return {"game": "topchicken", **rule.model_dump(), "updatedAt": now.isoformat()}
    raise ValueError("unknown record collection")


def prepare(
    verb: str, collection: str, rkey: str, did: str, args: dict, before: dict | None
) -> tuple[dict, dict | None]:
    """Build the exact dispatch arguments and resulting record for the judge."""
    creating = verb == "create_record"
    patch = args.get("record" if creating else "updates", {})
    if not isinstance(patch, dict) or (not patch and verb != "delete_record"):
        raise ValueError("supply a nonempty record or updates object")
    if collection in REVIEW_KEYS:
        patch = normalize(collection, rkey, verb, patch, before)
    uri = f"at://{did}/{collection}/{rkey}"
    if verb == "delete_record":
        return {"uri": uri}, None
    after = {**(before or {}), **patch}
    if after.get("$type", collection) != collection:
        raise ValueError("record type must match collection")
    if not creating:
        return {"uri": uri, "updates": patch}, after
    after["$type"] = collection
    after.setdefault("createdAt", datetime.now(UTC).isoformat().replace("+00:00", "Z"))
    payload = {"collection": collection, "record": after}
    if rkey:
        payload["rkey"] = rkey
    return payload, after
