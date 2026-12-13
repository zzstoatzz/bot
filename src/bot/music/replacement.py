"""Host-only, version-checked replacement of a Soundings release and its essay."""

import asyncio
import hashlib
import json
import sys
from dataclasses import asdict, replace

from atproto import models
from plyrfm.next import Release, prepare_wav, projection
from pydantic import BaseModel, Field

from bot.music import meter, studio
from bot.music.engine import render
from bot.music.release import BLOG, Article, authorize, prose, reserve
from bot.music.session import DID, bot_client, exclusive, ready

TRACK = "fm.plyr.track"


class Revision(BaseModel):
    previous: str = Field(pattern="^[0-9a-f]{16}$")
    take: str = Field(pattern="^[0-9a-f]{16}$")
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    article_cid: str = Field(min_length=1)
    article: Article
    request: str = Field(min_length=1)


def prepare(plan: Revision):
    with studio.connect() as db:
        if not db.execute(
            "SELECT 1 FROM releases WHERE take=? AND cid NOT IN ('','pending')",
            (plan.previous,),
        ).fetchone():
            raise ValueError("Expected an existing release")
        if not db.execute(
            "SELECT 1 FROM selections WHERE take=?", (plan.take,)
        ).fetchone():
            raise ValueError("Select the revised take first")
        parent = plan.take
        while parent:
            row = db.execute(
                "SELECT parent FROM takes WHERE id=?", (parent,)
            ).fetchone()
            parent = row[0] if row else None
            if parent == plan.previous:
                break
        else:
            raise ValueError("Not a revision of that take")
    old, _, cid = reserve(plan.previous)
    audio = meter.master(render(studio.read(plan.take)))
    if hashlib.sha256(audio).hexdigest() != plan.sha256:
        raise ValueError("Approved audio mismatch")
    report = meter.inspect_wav(audio)
    if (
        report["rail_samples"]
        or report["true_peak_dbtp"] >= 0
        or report["integrated_lufs"] is None
    ):
        raise ValueError("Unsafe master")
    if old.did != DID or plan.article.title != old.title:
        raise ValueError("Wrong artist or article")
    media = prepare_wav(audio, did=DID, title=old.title, artist=old.artist)
    if old.audio_cid == media.audio_cid:
        raise ValueError("No audio change")
    new = replace(
        old, audio_cid=media.audio_cid, size=media.size, duration=media.duration
    )
    return old, cid, new, audio


def snapshot(release: Release):
    client = bot_client.client
    head = client.com.atproto.sync.get_latest_commit({"did": DID}).cid
    rows = []
    for collection in (TRACK, BLOG):
        row = client.invoke_query(
            "com.atproto.repo.getRecord",
            params=models.ComAtprotoRepoGetRecord.Params(
                repo=DID, collection=collection, rkey=release.rkey
            ),
        ).content
        if (
            not isinstance(row, dict)
            or row.get("uri") != f"at://{DID}/{collection}/{release.rkey}"
            or not row.get("cid")
            or row["value"]["$type"] != collection
        ):
            raise ValueError("Unexpected release record")
        rows.append(row)
    return head, rows[0], rows[1]


def article_value(plan: Revision, release: Release, old: dict):
    key = release.rkey
    link = f"[Play on plyr.fm](https://next.plyr.fm/track/trk_{DID.split(':')[-1]}.{key}) · [Read with the player](https://phi.zzstoatzz.io/music/{key})"
    if (
        old.get("visibility") != "public"
        or old.get("title") != release.title
        or "soundings" not in old.get("tags", [])
        or link not in old["content"].split("\n\n")
    ):
        raise ValueError("Expected the public essay for this release")
    return {
        **old,
        "content": "\n\n".join([plan.article.introduction, link, *prose(plan.article)]),
    }


def commit(head: str, release: Release, document: dict):
    payload = models.ComAtprotoRepoApplyWrites.Data.model_validate(
        {
            "repo": DID,
            "swapCommit": head,
            "writes": [
                {
                    "$type": "com.atproto.repo.applyWrites#update",
                    "collection": collection,
                    "rkey": release.rkey,
                    "value": value,
                }
                for collection, value in ((TRACK, release.record()), (BLOG, document))
            ],
        }
    )
    bot_client.client.com.atproto.repo.apply_writes(payload)


async def revise(plan: Revision):
    await ready()
    if not studio.approved(plan.take) or not plan.request.strip():
        raise ValueError("Need exact take approval and operator request")
    old, cid, new, audio = await asyncio.to_thread(prepare, plan)
    head, track, blog = await asyncio.to_thread(snapshot, old)
    with studio.connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS revisions(
            take TEXT PRIMARY KEY, previous TEXT, before_blog TEXT, after_blog TEXT,
            article_cid TEXT, sha256 TEXT)""")
        row = db.execute(
            "SELECT * FROM revisions WHERE take=?", (plan.take,)
        ).fetchone()
        if row:
            before = json.loads(row["before_blog"])
            if (
                row["previous"] != plan.previous
                or before["cid"] != plan.article_cid
                or row["sha256"] != plan.sha256
                or json.loads(row["after_blog"])
                != article_value(plan, old, before["value"])
            ):
                raise ValueError("Conflicting reservation")
            document = json.loads(row["after_blog"])
        else:
            if (
                track["cid"] != cid
                or track["value"] != old.record()
                or blog["cid"] != plan.article_cid
            ):
                raise ValueError("Release changed since review")
            document = article_value(plan, old, blog["value"])
            db.execute(
                "INSERT INTO revisions VALUES (?,?,?,?,?,?)",
                (
                    plan.take,
                    plan.previous,
                    json.dumps(blog),
                    json.dumps(document),
                    "",
                    plan.sha256,
                ),
            )
            db.execute(
                "INSERT INTO releases VALUES (?,?,?,'pending')",
                (plan.take, json.dumps(asdict(new)), audio),
            )
    if (
        track["cid"] == cid
        and blog["cid"] == plan.article_cid
        and track["value"] == old.record()
        and not (row and row["article_cid"])
    ):
        await authorize(
            f"Replace approved public WAV on {old.uri} with {new.record()}",
            plan.request,
            "public_comment",
        )
        await authorize(
            "Revise existing public music essay with the approved player. "
            + document["content"],
            plan.request,
            "publish_blog_post",
        )
        blob = await asyncio.to_thread(
            bot_client.client.invoke_procedure,
            "com.atproto.repo.uploadBlob",
            content=audio,
            input_encoding="audio/wav",
        )
        if (
            not isinstance(blob.content, dict)
            or blob.content.get("blob") != new.record()["audioBlob"]
        ):
            raise ValueError("Unexpected uploaded WAV")
        await ready()
        if not studio.approved(plan.take):
            raise ValueError("Approval withdrawn")
        await asyncio.to_thread(commit, head, new, document)
        _, track, blog = await asyncio.to_thread(snapshot, new)
    if track["value"] != new.record() or blog["value"] != document:
        raise ValueError("Release changed or commit unconfirmed")
    with studio.connect() as db:
        db.execute("UPDATE releases SET cid=? WHERE take=?", (track["cid"], plan.take))
        db.execute(
            "UPDATE revisions SET article_cid=? WHERE take=?", (blog["cid"], plan.take)
        )
    print(new.uri, track["cid"], blog["cid"], flush=True)
    print(await asyncio.to_thread(projection, new.uri, track["cid"]))


if __name__ == "__main__":
    with exclusive():
        asyncio.run(revise(Revision.model_validate_json(sys.stdin.read(32000))))
