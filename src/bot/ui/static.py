from html import escape

from starlette.responses import HTMLResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope


class CachedStaticFiles(StaticFiles):
    """SvelteKit names everything under `_app/immutable/` by content hash, so
    those files never change; the html shell is what points at new ones."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            if path.startswith("_app/immutable/"):
                response.headers["Cache-Control"] = (
                    "public, max-age=31536000, immutable"
                )
            elif response.media_type == "text/html":
                response.headers["Cache-Control"] = "no-cache"
        return response


def reading_page(shell: str, path: str, public_map: dict) -> HTMLResponse:
    stamp = escape(public_map.get("checked_at") or "Waiting for the first check")
    overview = """<p>Phi follows conversations and curated feeds on Bluesky,
    looks for changing topics in Coral, searches the web and follows sources
    through <a href="https://semble.so/profile/phi.zzstoatzz.io">Semble</a>.
    She can save public cards and connections there, keep private notebook
    entries, publish a post or reply, or simply read.</p>"""
    if path.rstrip("/") == "/diagnostic":
        title = "Phi · Context map"
        body = (
            "<h1>How Phi discovers people</h1>"
            + overview
            + """
        <h2>Nate’s likes</h2>
        <p>Hub exports public likes hourly. Dagster checks that at least 30
        distinct authors have readable posts before replacing the discovery pool.
        A failed check keeps the previous pool for up to three hours.</p>
        <p>Phi applies prior exchanges and notebook exclusions locally.
        Private messages skip discovery.</p>"""
        )
        sources = "".join(
            f"<li>{escape(name)} from {escape(source)}</li>"
            for name, source in sorted(public_map["sources"].items())
        )
        if sources:
            body += f"<h2>Source directory</h2><ul>{sources}</ul>"
        body += '<p><a href="/">Phi</a></p>'
    else:
        title = "Phi · Discovery"
        body = (
            "<h1>How Phi reads</h1>"
            + overview
            + """
        <p>Dagster also checks a pool of writers from Nate’s public likes.</p>
        <p><a href="/api/research">Research data</a> ·
        <a href="/api/abilities">Capabilities</a> ·
        <a href="/diagnostic">Source directory</a></p>"""
        )
    body += f'<p>Likes pool last published · {stamp}</p><a href="/api/context/map">Public context data</a>'
    html = shell.replace("</head>", f"<title>{title}</title></head>", 1).replace(
        '<p id="boot-note" role="status">Loading Phi…</p>',
        f'<main id="boot-note">{body}</main>',
        1,
    )
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})
