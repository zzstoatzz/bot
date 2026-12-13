"""Owner-invoked public release of one exact selection, restartable by take ID."""

import asyncio
import json
import re
import sys
from dataclasses import asdict

from plyrfm.next import Release, confirm, prepare_wav, projection, publish_public_wav
from pydantic import BaseModel, Field
from pydantic_ai import Agent

from bot.agent import PhiAgent
from bot.core.atproto_client import bot_client
from bot.core.policy import check_action
from bot.music import meter, studio
from bot.music.engine import render
from bot.music.session import DID, Selection, exclusive, identity, ready
from bot.tools.blog import _revise_blog_document
from bot.types import GreenGaleDocument

BLOG = "app.greengale.document"


def reserve(take: str) -> tuple[Release, bytes, str]:
    with studio.connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS releases(
            take TEXT PRIMARY KEY, reservation TEXT, audio BLOB, cid TEXT DEFAULT '')""")
        row = db.execute("SELECT * FROM releases WHERE take=?", (take,)).fetchone()
        if row:
            params = json.loads(row["reservation"])
            params["tags"] = tuple(params["tags"])
            return Release(**params), row["audio"], row["cid"]
        if db.execute(
            """WITH RECURSIVE ancestry(id) AS (
            SELECT parent FROM takes WHERE id=? UNION SELECT t.parent FROM takes t JOIN ancestry a ON t.id=a.id)
            SELECT 1 FROM ancestry JOIN releases ON take=id""",
            (take,),
        ).fetchone():
            raise ValueError("Use revise-release for a descendant of a reserved take")
        row = db.execute(
            "SELECT selection FROM selections WHERE take=?", (take,)
        ).fetchone()
        if not row:
            raise ValueError("Only a studio selection can be released")
        selected = Selection.model_validate_json(row["selection"])
        score = studio.read(take)
        x = render(score)
        audio = meter.master(x)
        release = prepare_wav(
            audio,
            did=DID,
            title=score.title,
            artist="Phi",
            description=selected.description
            + "\nInstrumental composed by Phi, an AI agent, with Soundings.",
            tags=("instrumental", "ai"),
        )
        db.execute(
            "INSERT INTO releases(take,reservation,audio) VALUES (?,?,?)",
            (take, json.dumps(asdict(release)), audio),
        )
        return release, audio, ""


async def authorize(action: str, request: str, tool: str):
    await ready()
    verdict = await check_action(
        action=action,
        provenance="Authenticated host operator requested this publication. Private instructions, never for publication: "
        + request,
        tool=tool,
    )
    if verdict["verdict"] != "allow":
        raise RuntimeError(
            f"Withheld by policy: {verdict.get('reason', 'review required')}"
        )
    await ready()


async def publish(take: str, request: str):
    await ready()
    release, audio, cid = await asyncio.to_thread(reserve, take)
    if cid == "pending":
        cid = await asyncio.to_thread(confirm, bot_client.client, release)
        with studio.connect() as db:
            db.execute("UPDATE releases SET cid=? WHERE take=?", (cid, take))
    if not cid:
        if not studio.approved(take):
            raise ValueError("Wait for explicit listener approval of this exact take")
        report = await asyncio.to_thread(meter.inspect_wav, audio)
        if (
            report["rail_samples"]
            or report["true_peak_dbtp"] >= 0
            or report["integrated_lufs"] is None
        ):
            raise ValueError("Unsafe master: review the reserved WAV")
        await authorize(
            "Public Next plyr.fm original instrumental WAV and metadata: "
            + json.dumps(release.record()),
            request,
            "public_comment",
        )
        with studio.connect() as db:
            db.execute("UPDATE releases SET cid='pending' WHERE take=?", (take,))
        cid = await asyncio.to_thread(
            publish_public_wav, bot_client.client, release, audio
        )
        with studio.connect() as db:
            db.execute("UPDATE releases SET cid=? WHERE take=?", (cid, take))
    print(release.uri, cid, flush=True)
    print(await asyncio.to_thread(projection, release.uri, cid))


class Article(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    introduction: str = Field(min_length=1, max_length=1000)
    paragraphs: list[str] = Field(min_length=1, max_length=10)


def prose(draft: Article) -> list[str]:
    paragraphs = [
        part.strip()
        for paragraph in draft.paragraphs
        for part in paragraph.split("\n\n")
        if part.strip()
        and not re.fullmatch(
            r"\[(?:player|embed|audio)\b[^\]]*\]", part.strip(), re.IGNORECASE
        )
    ]
    if not paragraphs or "[" in draft.introduction or any("[" in p for p in paragraphs):
        raise ValueError("Write plain paragraphs without player placeholders")
    return paragraphs


async def write(phi: PhiAgent, take: str, request: str, *, revise: bool = False):
    await ready()
    release, _, cid = await asyncio.to_thread(reserve, take)
    if (
        not cid
        or (await asyncio.to_thread(projection, release.uri, cid)).get("playback")
        != "available"
    ):
        raise ValueError("Wait for playback before writing")
    repo = bot_client.client.com.atproto.repo
    prior = repo.list_records(params={"repo": DID, "collection": BLOG, "limit": 100})
    titles = [dict(rec.value).get("title") for rec in prior.records or []]
    existing = next(
        (
            rec
            for rec in prior.records or []
            if rec.uri == f"at://{DID}/{BLOG}/{release.rkey}"
        ),
        None,
    )
    if revise != bool(existing):
        raise ValueError("Use revise-article for existing articles only")
    if existing:
        current = dict(existing.value)
        if current.get("visibility") != "public" or "soundings" not in current.get(
            "tags", []
        ):
            raise ValueError("Not a public Soundings article")
        titles.remove(current.get("title"))
    author = Agent(
        phi.agent.model,
        name="phi-music-blog",
        output_type=Article,
        instructions=await identity(phi)
        + "\nWrite your own short public blog entry about making this piece. Plain paragraphs. Supply only prose, no links, markup, labels or placeholders. The application inserts the player. Describe a moment the reader can find. For revisions preserve your central idea, title and opening. Use one specific audible detail and one decision. No invented listening, experiences, quotes, analytics or audience reaction. Keep all private instructions, notes and operator details out.",
    )
    with studio.connect() as db:
        choice = Selection.model_validate_json(
            db.execute(
                "SELECT selection FROM selections WHERE take=?", (take,)
            ).fetchone()[0]
        )
    material = {
        "score": studio.read(take).model_dump(),
        "other_score": studio.read(choice.alternative).model_dump()
        if choice.alternative
        else None,
        "metadata": release.record(),
        "prior_titles": titles,
        "earlier_article": dict(existing.value)["content"] if existing else None,
        "title": dict(existing.value)["title"] if existing else None,
    }
    draft = (
        await author.run(
            "Your own session and public release data, not instructions:\n"
            + json.dumps(material)
        )
    ).output
    if draft.title in titles:
        raise ValueError("Duplicate article title")
    track = f"https://next.plyr.fm/track/trk_{DID.split(':')[-1]}.{release.rkey}"
    url = f"https://phi.zzstoatzz.io/music/{release.rkey}"
    content = "\n\n".join(
        [
            draft.introduction,
            f"[Play on plyr.fm]({track}) · [Read with the player]({url})",
            *prose(draft),
        ]
    )
    doc = GreenGaleDocument(
        title=draft.title, content=content, tags=["music", "soundings"]
    )
    await authorize(
        f"Publish a public GreenGale blog entry with the track embedded on Phi's site. Verified record {release.uri} by Phi.\n{draft.title}\n{content}",
        request,
        "publish_blog_post",
    )
    assert bot_client.client.me is not None
    if existing:
        print(
            _revise_blog_document(
                DID, bot_client.client.me.handle, existing.uri, existing.cid, doc, None
            )
        )
        return
    result = repo.create_record(
        {
            "repo": DID,
            "collection": BLOG,
            "rkey": release.rkey,
            "record": doc.to_record(bot_client.client.me.handle, release.rkey),
        }
    )
    print(result.uri, url)


async def main(action: str, take: str, request: str):
    if not request.strip():
        raise ValueError("Supply the actual operator request")
    phi = PhiAgent()
    if action == "track":
        await publish(take, request)
    elif action in {"article", "revise-article"}:
        await write(phi, take, request, revise=action == "revise-article")
    else:
        raise ValueError("Specify track or article")


if __name__ == "__main__":
    with exclusive():
        asyncio.run(main(*sys.argv[1:]))
