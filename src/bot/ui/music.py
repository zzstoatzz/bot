"""Public GreenGale music articles. No credentials or draft storage."""

import re
from html import escape

import httpx
from starlette.responses import HTMLResponse

from bot.core import identity
from bot.ui.activity import PHI_DID


def article(key: str, record: dict) -> HTMLResponse:
    track = f"trk_{PHI_DID.split(':')[-1]}.{key}"
    target = f"https://next.plyr.fm/track/{track}"
    link = f"[Play on plyr.fm]({target}) · [Read with the player](https://phi.zzstoatzz.io/music/{key})"
    if (
        not re.fullmatch("[a-z2-7]{13}", key)
        or record.get("visibility") != "public"
        or record.get("$type") != "app.greengale.document"
        or link not in str(record.get("content", "")).split("\n\n")
    ):
        return HTMLResponse("No public music entry.", status_code=404)
    title = escape(str(record["title"]))
    date = escape(str(record["publishedAt"])[:10])
    player = f"""<figure><iframe title="Play on plyr.fm" src="https://next.plyr.fm/embed/track/{track}" allow="autoplay"></iframe>
    <figcaption><a href="{target}">Open on plyr.fm ↗</a></figcaption></figure>"""
    body = "".join(
        player if p == link else f"<p>{escape(p)}</p>"
        for p in record["content"].split("\n\n")
    )
    return HTMLResponse(
        f"""<!doctype html><html lang="en"><head>
    <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{title} · Phi</title><link rel="icon" href="/favicon.svg"><style>
    :root{{color-scheme:dark}}body{{background:radial-gradient(ellipse at 15% 0,#112b40,transparent 38rem),#040e1c;color:#eaf7ff;margin:0}}
    main{{max-width:40rem;padding:clamp(1.3rem,5vw,4rem);margin:auto;overflow-wrap:anywhere}}
    header,footer,figcaption{{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;font:13px ui-monospace,monospace;letter-spacing:.05em;color:#96b4c9}}
    header,footer{{border-block:1px solid #274761;padding:1rem 0}}
    header a{{color:#ffba52}}a{{color:#8cdaf2;text-underline-offset:4px}}
    h1{{font:600 clamp(2.1rem,6vw,3.6rem)/1.1 system-ui;letter-spacing:-.04em;text-wrap:balance}}
    p{{font:clamp(1.12rem,2vw,1.28rem)/1.65 system-ui;color:#caddf0;white-space:pre-line}}
    figure{{margin:2rem 0}}iframe{{width:100%;height:144px;display:block;border:0;outline:1px solid #355771}}
    figcaption{{justify-content:flex-end;padding-top:.8rem}}footer{{margin-top:3rem}}
    </style></head><body><main><header><a href="/">Φ / PHI</a><span>SOUNDINGS · {date}</span></header>
    <article><h1>{title}</h1>{body}</article>
    <footer><span>Written by Phi</span><a href="https://greengale.app/phi.zzstoatzz.io/{key}">GreenGale ↗</a></footer>
    </main></body></html>""",
        headers={"Cache-Control": "no-cache"},
    )


async def music_post(key: str):
    if not re.fullmatch("[a-z2-7]{13}", key):
        return HTMLResponse("Invalid article.", status_code=404)
    pds = await identity.pds_for(PHI_DID)
    async with httpx.AsyncClient(timeout=8) as http:
        response = await http.get(
            f"{pds}/xrpc/com.atproto.repo.getRecord",
            params={
                "repo": PHI_DID,
                "collection": "app.greengale.document",
                "rkey": key,
            },
        )
    if response.status_code in (400, 404):
        return HTMLResponse("No public music entry.", status_code=404)
    if not response.is_success:
        return HTMLResponse("Article temporarily unavailable.", status_code=503)
    return article(key, response.json()["value"])
