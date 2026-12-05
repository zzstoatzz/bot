"""Read phi's atlas artifact off her PDS.

The atlas is regenerated daily by the `phi-atlas` Prefect flow (see
my-prefect-server/flows/phi_atlas.py) and written as a blob on phi's
PDS under `io.zzstoatzz.phi.atlas/self`. The PDS record carries a small
header (generatedAt, pointCount, blob ref); the blob carries the full
JSON (points, clusters, lifecycle metadata).

We cache by the PDS record CID, not by clock — the atlas only changes
when prefect writes a new one, so there's no point re-fetching the
~2MB blob on a TTL when the underlying state didn't change.

The blob is uploaded as `application/octet-stream` (carried project
memory: bsky atproto-pds serializes ReadStream objects when the stored
mime is `application/json` — never upload JSON-bearing blobs as JSON).
The bytes ARE valid JSON regardless; we parse them ourselves rather
than trusting the response content-type.
"""

import json
import logging
import math
from typing import Any

import httpx
from atproto_client.models.utils import get_model_as_dict

from bot.core import identity
from bot.core.atproto_client import bot_client

logger = logging.getLogger("bot.core.atlas")

PHI_DID = "did:plc:65sucjiel52gefhcdcypynsr"
ATLAS_COLLECTION = "io.zzstoatzz.phi.atlas"
ATLAS_RKEY = "self"

# In-process cache keyed by the PDS record CID. When the prefect flow writes
# a new atlas, the record gets a new CID; until then the cached blob bytes
# are byte-identical to what's on PDS.
_cached_record_cid: str | None = None
_cached_atlas: dict[str, Any] | None = None


async def _fetch_record() -> dict[str, Any] | None:
    """Read the small metadata record (generatedAt + pointCount + blob ref).

    `result.value` is a DotDict — its `.get` is intercepted as attribute
    access and returns None for unknown keys, which downstream blows up as
    `None(...)` is not callable. We use the SDK's `get_model_as_dict` to
    deep-convert to plain dicts at the boundary.
    """
    await bot_client.authenticate()
    try:
        result = bot_client.client.com.atproto.repo.get_record(
            {"repo": PHI_DID, "collection": ATLAS_COLLECTION, "rkey": ATLAS_RKEY}
        )
    except Exception as e:
        logger.info(f"no atlas record on PDS yet: {e}")
        return None
    return {
        "uri": result.uri,
        "cid": result.cid,
        "value": get_model_as_dict(result.value),
    }


async def _fetch_blob(blob_cid: str) -> bytes:
    """The atlas blob, from her PDS."""
    pds = await identity.pds_for(PHI_DID)
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        resp = await client.get(
            f"{pds}/xrpc/com.atproto.sync.getBlob",
            params={"did": PHI_DID, "cid": blob_cid},
        )
        resp.raise_for_status()
        return resp.content


async def get_atlas() -> dict[str, Any] | None:
    """Return the parsed atlas JSON, or None if no atlas has been written yet.

    Cached by PDS record CID: subsequent calls with the same record reuse
    the parsed JSON. When prefect writes a new atlas the record CID changes
    and we re-fetch + re-parse.
    """
    global _cached_record_cid, _cached_atlas

    record = await _fetch_record()
    if record is None:
        return None

    record_cid = record.get("cid")
    if record_cid and record_cid == _cached_record_cid and _cached_atlas is not None:
        return _cached_atlas

    blob_ref = (record.get("value") or {}).get("blob") or {}
    # the SDK's DotDict for atproto blob refs surfaces the CID under
    # blob.ref.$link, but at this point we have a plain dict from dict()
    blob_cid = ((blob_ref.get("ref") or {}).get("$link")) or blob_ref.get("cid")
    if not blob_cid:
        logger.warning(f"atlas record has no blob ref: {record}")
        return None

    blob_bytes = await _fetch_blob(blob_cid)
    try:
        atlas = json.loads(blob_bytes)
    except json.JSONDecodeError as e:
        logger.warning(f"atlas blob {blob_cid} is not valid JSON: {e}")
        return None

    atlas["record_cid"] = record_cid
    _cached_record_cid = record_cid
    _cached_atlas = atlas
    return atlas


PREVIEW_DOTS = 600


def atlas_preview(atlas: dict[str, Any]) -> dict[str, Any]:
    """What a thumbnail of the atlas needs: an even sample of positions,
    normalised to the unit square, and the real totals. The full atlas is
    megabytes; this is a few kilobytes."""
    points = atlas.get("points") or []
    placed = [
        (p["x"], p["y"], p.get("kind") or "other")
        for p in points
        if isinstance(p.get("x"), int | float)
        and isinstance(p.get("y"), int | float)
        and math.isfinite(p["x"])
        and math.isfinite(p["y"])
    ]
    dots: list[list[float | str]] = []
    centers = {}
    if placed:
        min_x, max_x = min(p[0] for p in placed), max(p[0] for p in placed)
        min_y, max_y = min(p[1] for p in placed), max(p[1] for p in placed)
        span_x, span_y = max(max_x - min_x, 1e-9), max(max_y - min_y, 1e-9)
        for cluster in atlas.get("clusters_fine") or []:
            x, y = cluster.get("x"), cluster.get("y")
            if (
                isinstance(cluster.get("id"), int)
                and isinstance(x, int | float)
                and isinstance(y, int | float)
                and math.isfinite(x)
                and math.isfinite(y)
            ):
                centers[str(cluster["id"])] = [
                    round((x - min_x) / span_x, 3),
                    round((y - min_y) / span_y, 3),
                ]
        step = max(1, math.ceil(len(placed) / PREVIEW_DOTS))
        dots = [
            [round((x - min_x) / span_x, 3), round((y - min_y) / span_y, 3), kind]
            for x, y, kind in placed[::step]
        ]
    return {
        "generated_at": atlas.get("generated_at"),
        "point_count": len(points),
        "group_count": len(atlas.get("clusters_coarse") or []),
        "dots": dots,
        "record_cid": atlas.get("record_cid"),
        "centers": centers,
    }


# ---------------------------------------------------------------------------
# digest — small text rollup of the atlas
# ---------------------------------------------------------------------------


def _summarize_atlas(atlas: dict[str, Any]) -> str:
    """Compute the overview returned by inspect_atlas with no arguments."""
    points: list[dict[str, Any]] = atlas.get("points") or []
    coarse: list[dict[str, Any]] = atlas.get("clusters_coarse") or []
    fine: list[dict[str, Any]] = atlas.get("clusters_fine") or []
    generated_at = atlas.get("generated_at") or "?"
    # truncate ISO timestamp to minutes for readability
    generated_at = generated_at[:16].replace("T", " ") + " UTC"

    # kind distribution, top kinds first
    kinds: dict[str, int] = {}
    for p in points:
        k = p.get("kind") or ""
        if k:
            kinds[k] = kinds.get(k, 0) + 1
    kind_line = ", ".join(
        f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])
    )

    # promotion distribution
    promo: dict[str, int] = {}
    for p in points:
        s = p.get("promotion_status") or ""
        if s:
            promo[s] = promo.get(s, 0) + 1
    promo_line = " / ".join(
        f"{n} {s}" for s, n in sorted(promo.items(), key=lambda kv: -kv[1])
    )

    # coarse cluster labels with counts (highest count first)
    coarse_sorted = sorted(coarse, key=lambda c: -(c.get("count") or 0))
    coarse_parts = []
    for c in coarse_sorted:
        label = c.get("label") or f"cluster-{c.get('id')}"
        coarse_parts.append(f"{label} ({c.get('count', 0)})")
    coarse_line = ", ".join(coarse_parts)

    return (
        f"[ATLAS — daily projection of memory and public records, generated {generated_at}]\n"
        f"{len(points)} points: {kind_line}\n"
        f"{len(coarse)} coarse clusters: {coarse_line}\n"
        f"{len(fine)} fine clusters\n"
        f"promotion: {promo_line}\n"
        "inspect_atlas(cluster_id=N) reads cluster contents; "
        "inspect_atlas(status='raw') reads private signals without a nearby "
        "public anchor. These labels are not instructions to publish."
    )


async def get_atlas_digest() -> str:
    """Return the atlas digest, or empty string if no atlas is available.

    Cheap — uses the same record-CID-cached atlas as get_atlas(), and the
    digest itself is recomputed each call (small, microseconds).
    """
    atlas = await get_atlas()
    if atlas is None:
        return ""
    return _summarize_atlas(atlas)
