"""Phi's notebook as lore memory files in a permissioned space on her PDS.

Pages are `tech.waow.lore.file` records in the `tech.waow.lore.memory` space
`notebook`, owned by Phi, with the owner added as a read-only member. Every
write also creates a `tech.waow.lore.revision` record in the same commit, so
past text is kept, and the atomic create is what refuses a lost race. The
record shapes are lore's (https://lore.waow.tech), so lore can read them.
"""

import asyncio
import logging
from datetime import UTC, datetime

import httpx

from bot.config import settings
from bot.core import identity

logger = logging.getLogger(__name__)

SPACE_TYPE = "tech.waow.lore.memory"
FILE = "tech.waow.lore.file"
REVISION = "tech.waow.lore.revision"
SPACE_KEY = "notebook"
BATCH = 25
USER_AGENT = "phi (phi.zzstoatzz.io)"


class LoreError(Exception):
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(f"{code}: {message}" if message else code)
        self.status = status
        self.code = code


class Conflict(Exception):
    """Another write landed first, or the page moved past the expected revision."""


def rkey_for(name: str) -> str:
    return name.replace("/", ":")


def name_for(rkey: str) -> str:
    return rkey.replace(":", "/")


def revision_key(rkey: str, n: int) -> str:
    return f"{rkey}~{n}"


def describe(name: str, content: str) -> str:
    """One index line for lore readers: the page's first non-empty line."""
    if name == "index":
        return "Phi's notebook index: what she keeps and where."
    line = next((s.strip() for s in content.splitlines() if s.strip()), "")
    return (line[:200] + "…") if len(line) > 200 else (line or "(archived)")


def now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _records(
    name: str, content: str, revision: int, written_at: str
) -> tuple[dict, dict]:
    rkey = rkey_for(name)
    base = {
        "name": name[:100],
        "description": describe(name, content),
        "content": content,
    }
    file = {"$type": FILE, **base, "updatedAt": written_at, "revision": revision}
    rev = {
        "$type": REVISION,
        "file": rkey,
        "revision": revision,
        **base,
        "createdAt": written_at,
    }
    return file, rev


def _create(collection: str, rkey: str, value: dict) -> dict:
    return {
        "$type": "com.atproto.space.applyWrites#create",
        "collection": collection,
        "rkey": rkey,
        "value": value,
    }


def _update(collection: str, rkey: str, value: dict) -> dict:
    return {
        **_create(collection, rkey, value),
        "$type": "com.atproto.space.applyWrites#update",
    }


def page_of(value: dict, rkey: str, *, revision_record: bool = False) -> dict:
    return {
        "name": name_for(value.get("file", rkey) if revision_record else rkey),
        "revision": int(value.get("revision", 0)),
        "content": value.get("content", ""),
        "written_at": value.get("createdAt" if revision_record else "updatedAt", ""),
    }


class Lore:
    """XRPC calls for Phi's own notebook space, over her account session."""

    def __init__(
        self,
        session=None,
        transport: httpx.AsyncBaseTransport | None = None,
        skey: str = SPACE_KEY,
    ):
        self._session = session
        self._skey = skey
        self._transport = transport
        self._ready = False
        self._lock = asyncio.Lock()

    async def _auth(self) -> tuple[str, str, str]:
        """(pds, did, access token) from the bot's account session."""
        if self._session is not None:
            return await self._session()
        from bot.core.atproto_client import bot_client  # circular at import time

        await bot_client.authenticate()
        client = bot_client.client
        if await asyncio.to_thread(client._should_refresh_session):
            await asyncio.to_thread(client._refresh_and_set_session)
        session = client._session
        if session is None:
            raise LoreError(401, "AuthenticationRequired", "no account session")
        did = client.me.did if client.me else session.did
        return await identity.pds_for(did), did, session.access_jwt

    async def _call(self, method: str, nsid: str, body: dict) -> dict:
        pds, _, token = await self._auth()
        headers = {"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=20, transport=self._transport) as http:
            if method == "GET":
                r = await http.get(f"{pds}/xrpc/{nsid}", params=body, headers=headers)
            else:
                r = await http.post(f"{pds}/xrpc/{nsid}", json=body, headers=headers)
        if r.status_code >= 400:
            try:
                err = r.json()
            except ValueError:
                err = {}
            raise LoreError(
                r.status_code,
                err.get("error", str(r.status_code)),
                err.get("message", ""),
            )
        return r.json() if r.content else {}

    async def ensure(self) -> str:
        """Create the notebook space once and keep the owner as a reader."""
        _, did, _ = await self._auth()
        space = f"at:space/{did}/{SPACE_TYPE}/{self._skey}"
        if self._ready:
            return space
        async with self._lock:
            if self._ready:
                return space
            try:
                await self._call(
                    "POST",
                    "com.atproto.space.createSpace",
                    {
                        "spaceType": SPACE_TYPE,
                        "skey": self._skey,
                        "policy": {"$type": "com.atproto.memberspace.policy"},
                    },
                )
                logger.info("created lore notebook space %s", space)
            except LoreError as e:
                if e.code != "SpaceAlreadyExists":
                    raise
            await self._call(
                "POST",
                "com.atproto.memberspace.putMembers",
                {
                    "space": space,
                    "members": [
                        {"did": settings.owner_did, "read": True, "write": False}
                    ],
                },
            )
            self._ready = True
        return space

    async def get(self, collection: str, rkey: str) -> dict | None:
        space = await self.ensure()
        _, did, _ = await self._auth()
        try:
            out = await self._call(
                "GET",
                "com.atproto.space.getRecord",
                {"space": space, "repo": did, "collection": collection, "rkey": rkey},
            )
        except LoreError as e:
            if e.code in ("RecordNotFound", "SpaceNotFound"):
                return None
            raise
        return out.get("value")

    async def records(self, collection: str, *, values: bool = True) -> list[dict]:
        space = await self.ensure()
        _, did, _ = await self._auth()
        out: list[dict] = []
        cursor = None
        while True:
            params = {
                "space": space,
                "repo": did,
                "collection": collection,
                "limit": 1000,
            }
            if not values:
                params["excludeValues"] = "true"
            if cursor:
                params["cursor"] = cursor
            page = await self._call("GET", "com.atproto.space.listRecords", params)
            out.extend(page.get("records", []))
            cursor = page.get("cursor")
            if not cursor or not page.get("records"):
                return out

    async def apply(self, writes: list[dict]) -> None:
        space = await self.ensure()
        _, did, _ = await self._auth()
        try:
            await self._call(
                "POST",
                "com.atproto.space.applyWrites",
                {"space": space, "repo": did, "writes": writes},
            )
        except LoreError as e:
            if e.code in ("RecordAlreadyExists", "RecordNotFound"):
                raise Conflict(str(e)) from e
            raise

    async def files(self) -> dict[str, dict]:
        """Every current page by name."""
        return {
            name_for(r["rkey"]): page_of(r.get("value") or {}, r["rkey"])
            for r in await self.records(FILE)
        }

    async def file(self, name: str) -> dict | None:
        value = await self.get(FILE, rkey_for(name))
        return page_of(value, rkey_for(name)) if value else None

    async def revision(self, name: str, n: int) -> dict | None:
        rkey = rkey_for(name)
        value = await self.get(REVISION, revision_key(rkey, n))
        if not value or value.get("file") != rkey:
            return None
        return page_of(value, rkey, revision_record=True)

    async def write(self, name: str, content: str, expected: int) -> dict:
        """Write revision expected+1, or raise Conflict and write nothing."""
        rkey = rkey_for(name)
        current = await self.get(FILE, rkey)
        base = int(current.get("revision", 0)) if current else 0
        if base != expected:
            raise Conflict(f"{name} is at revision {base}")
        n = base + 1
        written_at = now()
        file, rev = _records(name, content, n, written_at)
        await self.apply(
            [
                _create(REVISION, revision_key(rkey, n), rev),
                (_update if current else _create)(FILE, rkey, file),
            ]
        )
        return {
            "name": name,
            "revision": n,
            "content": content,
            "written_at": written_at,
        }

    async def carry(self, name: str, revisions: list[dict]) -> dict:
        """Copy a page's old revisions with their numbers and dates, then its file.

        Revisions already present (an interrupted carry) are skipped, so this
        can be retried. The file is created last, so a page exists on lore only
        once its whole history does.
        """
        rkey = rkey_for(name)
        present = {
            r["rkey"]
            for r in await self.records(REVISION, values=False)
            if r["rkey"].startswith(f"{rkey}~")
        }
        pending = []
        for page in sorted(revisions, key=lambda p: p["revision"]):
            key = revision_key(rkey, page["revision"])
            if key in present:
                continue
            _, rev = _records(
                name, page["content"], page["revision"], _iso(page["written_at"])
            )
            pending.append(_create(REVISION, key, rev))
        for i in range(0, len(pending), BATCH):
            await self.apply(pending[i : i + BATCH])
        latest = max(revisions, key=lambda p: p["revision"])
        file, _ = _records(
            name, latest["content"], latest["revision"], _iso(latest["written_at"])
        )
        await self.apply([_create(FILE, rkey, file)])
        return page_of(file, rkey)


def _iso(stamp: str) -> str:
    return (
        datetime.fromisoformat(stamp).astimezone(UTC).isoformat().replace("+00:00", "Z")
    )


lore = Lore()
