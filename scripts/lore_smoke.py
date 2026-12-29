"""Live check of bot.memory.lore against a real space host, in a throwaway space.

Usage: LORE_SMOKE_HANDLE=... LORE_SMOKE_PASSWORD=... python scripts/lore_smoke.py
Signs in with an account password, writes, races, reads history, carries a
page, then deletes the space. Prints no credentials.
"""

import asyncio
import os
import time

import httpx
from atproto import AsyncClient

from bot.core import identity
from bot.memory.lore import Conflict, Lore


async def main() -> None:
    client = AsyncClient()
    handle = os.environ["LORE_SMOKE_HANDLE"]
    did = (await client.com.atproto.identity.resolve_handle({"handle": handle})).did
    pds = await identity.pds_for(did)
    client = AsyncClient(pds)
    await client.login(handle, os.environ["LORE_SMOKE_PASSWORD"])

    async def session():
        return pds, did, client._session.access_jwt

    skey = f"notebook-smoke-{int(time.time())}"
    store = Lore(session=session, skey=skey)
    space = await store.ensure()
    print("space", space, "on", pds)
    try:
        a = await store.write("people/alice.bsky.social", "first", 0)
        b = await store.write("people/alice.bsky.social", "second", 1)
        assert (a["revision"], b["revision"]) == (1, 2)
        try:
            await store.write("people/alice.bsky.social", "stale", 1)
            raise AssertionError("stale write accepted")
        except Conflict:
            pass
        results = await asyncio.gather(
            store.write("race", "x", 0),
            store.write("race", "y", 0),
            return_exceptions=True,
        )
        assert sorted(type(r).__name__ for r in results) == ["Conflict", "dict"], (
            results
        )
        assert (await store.revision("people/alice.bsky.social", 1))[
            "content"
        ] == "first"
        old = [
            {
                "revision": n,
                "content": f"old {n}",
                "written_at": f"2026-12-{n:02d}T12:00:00+00:00",
            }
            for n in range(1, 31)
        ]
        carried = await store.carry("ledger/weekly-calls", old)
        assert carried["revision"] == 30
        assert (await store.revision("ledger/weekly-calls", 7))[
            "written_at"
        ] == "2026-12-07T12:00:00Z"
        assert (await store.write("ledger/weekly-calls", "new", 30))["revision"] == 31
        files = await store.files()
        assert set(files) == {
            "people/alice.bsky.social",
            "race",
            "ledger/weekly-calls",
        }, files
        print("ok: write, stale refusal, race, history, carry of 30 revisions, list")
    finally:
        async with httpx.AsyncClient() as http:
            r = await http.post(
                f"{pds}/xrpc/com.atproto.space.deleteSpace",
                json={"space": space},
                headers={
                    "Authorization": f"Bearer {client._session.access_jwt}",
                    "User-Agent": "phi-smoke",
                },
            )
            print("deleteSpace", r.status_code, r.text[:200])


asyncio.run(main())
