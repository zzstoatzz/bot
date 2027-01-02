"""FastAPI application for phi.

Serves:
- API endpoints under /api/* and /health (consumed by both the SvelteKit
  frontend and external automations)
- The SvelteKit static build mounted at / as a SPA (with fallback to
  index.html so client-side routes work). The frontend lives in
  bot/web/, builds to bot/web/build/, and is copied into the docker
  image at /app/web/.
"""

import asyncio
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import logfire
from fastapi import APIRouter, BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from turbopuffer import NotFoundError

from bot.config import settings
from bot.core import context_pipeline, model_health, ops_log, prior_coverage, watchdog
from bot.core.alert_watch import fold_firing, parse_webhook
from bot.core.architecture import architecture_model
from bot.core.atlas import atlas_preview, get_atlas
from bot.core.atproto_client import bot_client
from bot.core.cache_stability import cache_monitor
from bot.core.discovery_pool import get_filtered_pool
from bot.core.docket import get_docket
from bot.core.etiquette import board as etiquette_board
from bot.core.profile_manager import ProfileManager
from bot.core.research import archived_question, current_questions
from bot.core.tool_usage import board as tool_usage_board
from bot.logging_config import _clear_uvicorn_handlers
from bot.memory import NamespaceMemory, notebook
from bot.memory.namespace_memory import summary_is_current
from bot.services import ecosystem
from bot.services.colibri import start_colibri
from bot.services.noti_events import start_noti_watch
from bot.services.notification_poller import NotificationPoller
from bot.services.platform_events import watch as watch_platform
from bot.services.recovery_events import start_recovery_watch
from bot.services.typeahead_watch import watch as watch_typeahead
from bot.services.typesafe import close_client as close_typesafe_client
from bot.status import bot_status
from bot.ui import activity_router
from bot.ui.music import music_post
from bot.ui.static import CachedStaticFiles, reading_page
from bot.utils.rate_limit import client_ip

logger = logging.getLogger("bot.main")

logfire.configure(
    service_name="phi",
    service_version=settings.phi_revision or None,
    send_to_logfire=settings.logfire.send_to_logfire,
    environment=settings.logfire.environment,
    token=settings.logfire.write_token,
    console=logfire.ConsoleOptions(
        min_log_level="debug" if settings.debug else "info",
    ),
)

# instrument the interesting stuff — skip httpx (poll noise) since
# anthropic/openai integrations already trace their own HTTP calls.
# each call is wrapped individually so a missing dep degrades to a no-op.
for _instrument in (
    logfire.instrument_pydantic_ai,
    logfire.instrument_anthropic,
    logfire.instrument_openai,
):
    try:
        _instrument()
    except Exception as _e:
        logger.warning(f"logfire instrumentation failed ({_instrument.__name__}): {_e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    _clear_uvicorn_handlers()  # uvicorn re-installs handlers on startup
    logger.info(f"starting phi as @{settings.bluesky_handle}")

    await bot_client.authenticate()

    profile_manager = ProfileManager(bot_client.client)
    await profile_manager.initialize()
    app.state.profile_manager = profile_manager

    if settings.voice_reset:
        bot_status.record_paused()

    # Start notification polling and its health monitors.
    poller = NotificationPoller(bot_client)
    app.state.poller = poller
    await poller.start()
    watchdog_task = asyncio.create_task(watchdog.run(), name="watchdog")
    catalog_task = asyncio.create_task(context_catalog_loop(), name="context-catalog")
    noti_watch = start_noti_watch(poller.handler.agent)
    recovery_watch = start_recovery_watch(poller.handler.agent)
    colibri = start_colibri(poller.handler.agent)
    typeahead_watch = (
        asyncio.create_task(
            watch_typeahead(poller.handler.agent), name="typeahead-watch"
        )
        if settings.typeahead_watch_enabled and bot_client.client.me
        else None
    )
    platform_watch = (
        asyncio.create_task(watch_platform(poller.handler), name="platform-alerts")
        if settings.platform_mcp_enabled
        else None
    )

    # Tail phi's own repo commits from jetstream: [RECENT OPERATIONS] renders
    # from this event log (deletes and edits are invisible to listRecords),
    # and post creates keep the prior-coverage index live. Backfill runs in
    # the background so a cold index doesn't block startup.
    memory = poller.handler.agent.memory
    ops_consumer = None
    if bot_client.client.me:

        async def _index_post(row: ops_log.OpRow) -> None:
            if memory and row["record"]:
                await prior_coverage.index_post_value(
                    memory, row["rkey"], row["record"]
                )

        ops_consumer = ops_log.OpsLogConsumer(
            bot_client.client.me.did,
            on_post=_index_post,
        )
        await ops_consumer.start()
    app.state.ops_consumer = ops_consumer

    notebook_move = asyncio.create_task(notebook.move_first(), name="notebook-move")

    backfill_task = None
    if memory is not None:
        mem = memory

        async def _backfill() -> None:
            try:
                await prior_coverage.backfill_own_posts(bot_client, mem)
            except Exception as e:
                logger.warning(f"own-posts backfill failed: {e}")

        backfill_task = asyncio.create_task(_backfill(), name="own-posts-backfill")

    # Reflect the runtime pause rather than merely a running web server.
    await profile_manager.set_online_status(not bot_status.paused)

    logger.info("phi is online, listening for mentions")

    yield

    logger.info("shutting down phi")
    watchdog_task.cancel()
    catalog_task.cancel()
    if noti_watch:
        noti_watch.cancel()
        await asyncio.gather(noti_watch, return_exceptions=True)
    if platform_watch:
        platform_watch.cancel()
        await asyncio.gather(platform_watch, return_exceptions=True)
    if typeahead_watch:
        typeahead_watch.cancel()
        await asyncio.gather(typeahead_watch, return_exceptions=True)
    if recovery_watch:
        recovery_watch.cancel()
        await asyncio.gather(recovery_watch, return_exceptions=True)
    if colibri:
        colibri.cancel()
        await asyncio.gather(colibri, return_exceptions=True)
    notebook_move.cancel()
    if backfill_task:
        backfill_task.cancel()
    if ops_consumer:
        await ops_consumer.stop()
    await poller.stop()
    await close_typesafe_client()

    # Set offline status
    await profile_manager.set_online_status(False)

    logger.info("phi shutdown complete")


limiter = Limiter(key_func=client_ip, default_limits=["60/minute"])

app = FastAPI(
    title=settings.bot_name,
    description="phi: a bluesky bot with episodic memory",
    lifespan=lifespan,
)
app.state.limiter = limiter
# default_limits only apply through this middleware — without it the ceiling
# was decorative and only the two @limiter.limit routes were enforced. Note it
# cannot see the StaticFiles mount or the SPA fallback (a Mount has no
# .endpoint, so slowapi exempts it), which is why page loads and their assets
# are unaffected — and why this is not what stops a path scanner.
app.add_middleware(SlowAPIMiddleware)
app.add_exception_handler(
    RateLimitExceeded,
    lambda request, exc: JSONResponse(
        status_code=429,
        content={"error": "rate limit exceeded", "detail": str(exc)},
    ),
)

try:
    # comma-separated regexes matched against the full url. /health is fly's
    # check every few seconds; /_app/ is the sveltekit bundle served by the
    # StaticFiles mount below — one span per asset on every page load.
    logfire.instrument_fastapi(app, excluded_urls="/health,/_app/,/favicon")
except Exception as _e:
    logger.warning(f"logfire fastapi instrumentation failed: {_e}")

app.include_router(activity_router)


@app.get("/health")
@limiter.exempt
async def health():
    """Health check endpoint — fly's liveness probe and the frontend's status pill.

    503 when the poller is not running (and was not deliberately paused) or
    when no poll iteration has completed within ``health_stale_after``.
    The poller swallows most exceptions, so a wedged loop still says
    ``polling_active: true``; the heartbeat is the signal it cannot fake.
    A failing check only stops fly routing to the machine; the watchdog
    task (core/watchdog.py) applies the same decision and exits the
    process so fly restarts it.

    ``degraded`` (still 200) means the loop runs but a model's provider
    refuses its account (core/model_health.py): out of credits, or a key it
    rejects. A restart cannot fix that and a 503 would take the site off
    routing, so it is reported, not acted on.
    """
    age = bot_status.last_tick_age_s
    reason = watchdog.stale_reason(bot_status, settings.health_stale_after)
    down = model_health.unavailable()
    status = "unhealthy" if reason else "degraded" if down else "healthy"
    if not reason and down:
        reason = "; ".join(f"{m.model}: {m.reason}" for m in down)
    body = {
        "status": status,
        "polling_active": bot_status.polling_active,
        "paused": bot_status.paused,
        "last_tick_age_s": None if age is None else round(age, 1),
        "reason": reason,
        "models_unavailable": [m.as_dict() for m in down],
    }
    return JSONResponse(body, status_code=503 if status == "unhealthy" else 200)


def _check_control_token(request: Request):
    """Validate bearer token for control endpoints."""
    if not settings.control_token:
        return JSONResponse({"error": "control token not configured"}, status_code=503)
    auth = request.headers.get("authorization", "")
    if len(request.headers.getlist("authorization")) != 1 or not secrets.compare_digest(
        auth.encode(), f"Bearer {settings.control_token}".encode()
    ):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    return None


_dashboard: dict[str, float] = {}
_DASHBOARD_PATHS = {
    "/api/context/status",
    "/api/context/recheck",
    "/api/context/budget",
    "/api/context/budget/refresh",
    "/api/cache",
    "/api/context/lock",
}


def _dashboard_access(request: Request) -> bool:
    auth = request.headers.getlist("authorization")
    return bool(
        settings.control_token
        and len(auth) == 1
        and request.url.path in _DASHBOARD_PATHS
        and _dashboard.get(auth[0], 0) > time.monotonic()
    )


class OperatorRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def authorized(request: Request):
            response = (
                None if _dashboard_access(request) else _check_control_token(request)
            )
            if response is None:
                response = await handle(request)
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Vary"] = "Authorization"
            return response

        return authorized


operator = APIRouter(route_class=OperatorRoute)


@operator.post("/api/control/dashboard")
async def issue_dashboard():
    """Short-lived access to the context console, never to raw context or bot controls."""
    now = time.monotonic()
    for key in list(_dashboard):
        if _dashboard[key] <= now:
            del _dashboard[key]
    if len(_dashboard) >= 8:
        return JSONResponse({"error": "too many active sessions"}, status_code=429)
    key = secrets.token_urlsafe(32)
    _dashboard["Bearer " + key] = now + 900
    return {"ticket": key}


@operator.post("/api/context/lock")
async def lock_dashboard(request: Request):
    _dashboard.pop(request.headers.get("authorization", ""), None)
    return {"locked": True}


@app.get("/api/context/map")
async def context_map():
    return JSONResponse(
        context_pipeline.public_map(), headers={"Cache-Control": "no-store"}
    )


@operator.get("/api/context/status")
async def context_status():
    return context_pipeline.status()


@operator.post("/api/context/recheck")
@limiter.limit("3/minute")
async def context_recheck(request: Request):
    await context_pipeline.refresh_catalog()
    return context_pipeline.status()


@app.post("/api/control/pause")
async def pause(request: Request):
    """Pause notification processing. Unread notifications accumulate until resumed."""
    if err := _check_control_token(request):
        return err
    bot_status.record_paused()
    logger.info("paused via API")
    if pm := getattr(app.state, "profile_manager", None):
        await pm.set_online_status(False)
    return {"paused": True}


@app.post("/api/control/resume")
async def resume(request: Request):
    """Resume notification processing. Queued notifications will be processed on next poll."""
    if err := _check_control_token(request):
        return err
    if settings.voice_reset:
        return JSONResponse({"error": "voice reset is active"}, status_code=409)
    bot_status.record_resumed()
    logger.info("resumed via API")
    if pm := getattr(app.state, "profile_manager", None):
        await pm.set_online_status(True)
    return {"paused": False}


# Named scheduled passes an external scheduler (prefect) can kick off. The
# bot exposes WHAT can run; prefect owns WHEN — a new scheduled behavior
# should be a prefect deployment hitting this endpoint, not a poller slot.
_TRIGGER_SLOTS = {
    "cycle": lambda handler: handler.cycle,
    "reflection": lambda handler: handler.daily_reflection,
    "chicken-precheck": lambda handler: handler.chicken_precheck,
    "chicken-scout": lambda handler: handler.chicken_scout,
    "people": lambda handler: handler.people,
    "curation": lambda handler: handler.curation,
    "editorial": lambda handler: handler.editorial,
    "character-retro": lambda handler: handler.character_retro,
    "likes-review": lambda handler: handler.likes_review,
    "pull-review": lambda handler: handler.pull_review,
    "network-activity": lambda handler: handler.network_activity,
}

# slots that are about a specific thing rather than a clock: the JSON body's
# `material` is what woke phi, and it is required
_MATERIAL_SLOTS = {"pull-review", "network-activity"}


@app.post("/api/control/trigger/{slot}")
async def trigger_slot(slot: str, request: Request, background_tasks: BackgroundTasks):
    """Run a named scheduled pass in the background (bearer control token)."""
    if err := _check_control_token(request):
        return err
    if settings.voice_reset:
        return JSONResponse({"error": "voice reset is active"}, status_code=409)
    slot_fn = _TRIGGER_SLOTS.get(slot)
    if slot_fn is None:
        return JSONResponse(
            {"error": f"unknown slot {slot!r}", "slots": sorted(_TRIGGER_SLOTS)},
            status_code=404,
        )
    material = ""
    event_id = ""
    if slot in _MATERIAL_SLOTS:
        try:
            body = await request.json()
            material = str(body.get("material") or "")
            event_id = str(body.get("event_id") or "")
        except Exception:
            material = ""
        if not material:
            return JSONResponse(
                {"error": f"slot {slot!r} needs a JSON body with `material`"},
                status_code=400,
            )
    poller: NotificationPoller | None = getattr(app.state, "poller", None)
    if not poller:
        return JSONResponse({"error": "poller not available"}, status_code=503)
    if slot == "network-activity":
        if not event_id or len(event_id) > 200 or len(material) > 12000:
            return JSONResponse(
                {"error": "invalid network activity event"}, status_code=400
            )
        if event_id == bot_status.last_network_activity_id:
            return {"triggered": slot, "duplicate": True}
        if bot_status.paused:
            return JSONResponse({"error": "Phi is paused"}, status_code=409)
        bot_status.last_network_activity_id = event_id
        bot_status._save()
    if material:
        background_tasks.add_task(slot_fn(poller.handler), material)
    else:
        background_tasks.add_task(slot_fn(poller.handler))
    logger.info(f"{slot} triggered via API")
    return {"triggered": slot}


@app.post("/api/alerts")
async def alert_webhook(request: Request, background_tasks: BackgroundTasks):
    """Logfire pushes here the moment an alert fires (raw-data webhook).

    The token rides in the URL because logfire's webhook channels can't set
    headers. A new incident wakes phi through the same loop as any other
    signal; recurrences just update her incident record silently.
    """
    if settings.platform_mcp_enabled:
        return JSONResponse({"error": "retired"}, status_code=410)
    token = request.query_params.get("token", "")
    if not settings.alert_webhook_token or token != settings.alert_webhook_token:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    try:
        payload = await request.json()
    except Exception:
        payload = None
    logfire.info("alert webhook received", payload=payload)
    state = parse_webhook(payload)
    if state is None:
        return {"ok": True, "parsed": False}
    opened, incidents, cursor = fold_firing(
        state,
        bot_status.alert_incidents,
        bot_status.alert_watch_cursor,
        time.time(),
    )
    bot_status.alert_incidents = incidents
    bot_status.alert_watch_cursor = cursor
    bot_status._save()
    poller: NotificationPoller | None = getattr(app.state, "poller", None)
    if opened and poller and not bot_status.paused:
        material = f"{state['project']}/{state['name']}"
        if state.get("detail"):
            material += f": {state['detail']}"
        background_tasks.add_task(poller.handler.alerts, material)
        logger.info(f"alert webhook opened incident {state['key']}, waking phi")
    return {"ok": True, "opened": opened}


@app.post("/api/control/ecosystem")
async def ecosystem_signal(request: Request):
    if err := _check_control_token(request):
        return err
    try:
        data = await request.json()
    except ValueError:
        return JSONResponse({"error": "bad JSON"}, status_code=400)
    return await ecosystem.receive(data, request.app.state.poller.handler.agent)


@app.post("/api/control/post")
async def trigger_post(request: Request, background_tasks: BackgroundTasks):
    """Trigger one cognitive cycle immediately (legacy alias for trigger/cycle)."""
    return await trigger_slot("cycle", request, background_tasks)


_abilities_cache: list | None = None


@app.get("/api/abilities")
async def abilities():
    """Phi's currently-registered function-tools — name, docstring, and
    whether owner-gated. Pulled live from `PhiAgent.get_capabilities()`,
    which introspects the agent's registered function tools.

    Cached for the process lifetime: tools are registered at startup and
    don't change without a restart, so re-introspecting per request is
    pointless work.
    """
    global _abilities_cache
    if _abilities_cache is not None:
        return JSONResponse(_abilities_cache)
    poller = getattr(app.state, "poller", None)
    if poller is None:
        return JSONResponse({"error": "agent not ready"}, status_code=503)
    try:
        _abilities_cache = poller.handler.agent.get_capabilities()
        return JSONResponse(_abilities_cache)
    except Exception as e:
        logger.warning(f"abilities introspection failed: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/xrpc/io.zzstoatzz.phi.getAbilities")
async def xrpc_get_abilities():
    """Phi's tools and what each one costs if it goes wrong.

    The canonical form of /api/abilities, under phi's own namespace and
    shaped by lexicons/io/zzstoatzz/phi/getAbilities.json — the same pattern
    typeahead.waow.tech uses for tech.waow.typeahead.searchActors. The
    lexicon is what makes "every tool declares its risk" checkable rather
    than conventional: tests/test_abilities.py holds the code to it.

    Computed live from the running agent, so it cannot drift from what phi
    can actually do. /api/abilities is kept as an alias.
    """
    result = await abilities()
    if result.status_code != 200:
        return result
    return JSONResponse({"abilities": json.loads(result.body)})


_skills_cache: list | None = None


@app.get("/api/skills")
async def skills():
    """Phi's installed skill packages — load-on-demand domain knowledge.

    Walks `settings.skills_dir`, parses each `SKILL.md`'s frontmatter for
    name + description, lists sibling `.md` files as resources. Cached for
    process lifetime; skills register at startup like tools.
    """
    global _skills_cache
    if _skills_cache is not None:
        return JSONResponse(_skills_cache)
    import re

    base = Path(settings.skills_dir)
    if not base.exists():
        _skills_cache = []
        return JSONResponse(_skills_cache)

    out: list[dict] = []
    front_re = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
    name_re = re.compile(r"^name:\s*(.+?)\s*$", re.MULTILINE)
    desc_re = re.compile(
        r"^description:\s*(.+?)(?=\n\w+:|\Z)", re.MULTILINE | re.DOTALL
    )

    for entry in sorted(base.iterdir()):
        if not entry.is_dir():
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.exists():
            continue
        try:
            content = skill_md.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        m = front_re.match(content)
        if not m:
            continue
        front = m.group(1)
        name_m = name_re.search(front)
        desc_m = desc_re.search(front)
        name = name_m.group(1).strip() if name_m else entry.name
        description = " ".join(desc_m.group(1).split()).strip() if desc_m else ""
        resources = sorted(p.name for p in entry.iterdir() if p.suffix == ".md")
        out.append(
            {
                "name": name,
                "description": description,
                "resources": resources,
            }
        )
    _skills_cache = out
    return JSONResponse(out)


_user_view_cache: dict[str, tuple[float, dict]] = {}
_USER_VIEW_TTL = 60  # seconds


@operator.get("/api/users/{handle}")
async def user_view(handle: str):
    """What phi currently carries about a person — pure read of state.

    Joins per-kind counts, the synthesized relationship summary (written by
    the compact flow in my-prefect-server), and the most recent atomic
    observations. No embedding, no LLM, no fabrication — every field is a
    direct read of rows in the user's tpuf namespace.
    """
    now = time.monotonic()
    cached = _user_view_cache.get(handle)
    if cached and now < cached[0]:
        return JSONResponse(cached[1])

    poller: NotificationPoller | None = getattr(app.state, "poller", None)
    if poller is None:
        return JSONResponse({"error": "agent not ready"}, status_code=503)
    memory = poller.handler.agent.memory
    if memory is None:
        return JSONResponse({"error": "memory not configured"}, status_code=503)

    # Resolve DID — best effort; not all handles resolve (deleted accounts,
    # bridged-from-mastodon, etc). Endpoint still returns useful state without it.
    did: str | None = None
    try:
        await bot_client.authenticate()
        profile = bot_client.client.app.bsky.actor.get_profile(params={"actor": handle})
        did = profile.did
    except Exception:  # noqa: S110 - the status page renders without the DID
        pass

    user_ns = memory.get_user_namespace(handle)

    # Per-kind counts. top_k=200 is enough margin for the UI signal —
    # most users have far fewer of each kind, and >200 of any one kind
    # renders the same way visually anyway.
    counts: dict[str, int] = {"observation": 0, "interaction": 0, "summary": 0}
    recent_interactions: list[dict] | None = None
    for kind in counts:
        active_filter = (
            ["And", [["kind", "Eq", kind], ["status", "NotEq", "superseded"]]]
            if kind == "observation"
            else {"kind": ["Eq", kind]}
        )
        try:
            resp = user_ns.query(
                rank_by=("created_at", "desc"),
                top_k=200,
                filters=active_filter,
                include_attributes=True if kind == "interaction" else ["kind"],
            )
            counts[kind] = len(resp.rows or [])
            if kind == "interaction":
                recent_interactions = [
                    {
                        "id": str(row.id),
                        "content": getattr(row, "content", ""),
                        "created_at": getattr(row, "created_at", None),
                        "source_uris": getattr(row, "source_uris", []) or [],
                    }
                    for row in (resp.rows or [])[:5]
                ]
        except NotFoundError:
            if kind == "interaction":
                recent_interactions = []
        except Exception:  # noqa: S110 - a read failure stays distinct from an empty history
            pass

    # first_seen / last_seen across all kinds.
    first_seen: str | None = None
    last_seen: str | None = None
    try:
        latest = user_ns.query(
            rank_by=("created_at", "desc"),
            top_k=1,
            include_attributes=["created_at"],
        )
        if latest.rows:
            last_seen = getattr(latest.rows[0], "created_at", None)
        earliest = user_ns.query(
            rank_by=("created_at", "asc"),
            top_k=1,
            include_attributes=["created_at"],
        )
        if earliest.rows:
            first_seen = getattr(earliest.rows[0], "created_at", None)
    except Exception:  # noqa: S110 - first-seen stays unknown on a read failure
        pass

    # Summary — text + its created_at (one query, since we want both).
    summary_obj: dict | None = None
    try:
        summary_resp = user_ns.query(
            rank_by=("created_at", "desc"),
            top_k=1,
            filters={"kind": ["Eq", "summary"]},
            include_attributes=["content", "created_at"],
        )
        if summary_resp.rows:
            row = summary_resp.rows[0]
            created_at = getattr(row, "created_at", None)
            summary_obj = {
                "content": getattr(row, "content", ""),
                "created_at": created_at,
                "recalled": summary_is_current(created_at or ""),
            }
    except Exception:  # noqa: S110 - the summary stays absent on a read failure
        pass

    # Recent observations — content, tags, created_at, source_uris.
    recent_observations: list[dict] = []
    try:
        obs_resp = user_ns.query(
            rank_by=("created_at", "desc"),
            top_k=5,
            filters=[
                "And",
                [["kind", "Eq", "observation"], ["status", "NotEq", "superseded"]],
            ],
            include_attributes=["content", "tags", "created_at", "source_uris"],
        )
        for row in obs_resp.rows or []:
            recent_observations.append(
                {
                    "content": getattr(row, "content", ""),
                    "tags": getattr(row, "tags", []) or [],
                    "created_at": getattr(row, "created_at", None),
                    "source_uris": getattr(row, "source_uris", []) or [],
                }
            )
    except Exception:  # noqa: S110 - the list stays empty on a read failure
        pass

    is_stranger = await memory.is_stranger(handle)

    payload = {
        "handle": handle,
        "did": did,
        "is_stranger": is_stranger,
        "counts": counts,
        "first_seen": first_seen,
        "last_seen": last_seen,
        "summary": summary_obj,
        "recent_observations": recent_observations,
        "recent_interactions": recent_interactions,
    }
    _user_view_cache[handle] = (now + _USER_VIEW_TTL, payload)
    return JSONResponse(payload)


_discovery_cache_data: list | None = None
_discovery_cache_expires: float = 0.0
_DISCOVERY_CACHE_TTL = 60  # seconds


@operator.get("/api/discovery")
async def discovery():
    """Public candidates omit prior interactions. Notebook exclusions stay private."""
    global _discovery_cache_data, _discovery_cache_expires
    now = time.monotonic()
    if _discovery_cache_data is not None and now < _discovery_cache_expires:
        return JSONResponse(_discovery_cache_data)

    memory: NamespaceMemory | None = None
    if settings.turbopuffer_api_key and settings.openai_api_key:
        try:
            memory = NamespaceMemory(api_key=settings.turbopuffer_api_key)
        except Exception as e:
            logger.debug(f"discovery: memory client init failed: {e}")

    try:
        entries = await get_filtered_pool(memory)
    except Exception as e:
        logger.warning(f"discovery: get_filtered_pool failed: {e}")
        return JSONResponse([], status_code=200)

    _discovery_cache_data = entries
    _discovery_cache_expires = now + _DISCOVERY_CACHE_TTL
    return JSONResponse(entries)


_chicken_cache: dict[str, tuple[float, dict | list]] = {}
_CHICKEN_CACHE_TTL = 60  # seconds
_CHICKEN_API = "https://topchicken.cee.wtf/api"
_CHICKEN_PATHS = {
    "trader": lambda: (
        f"trader/{bot_client.client.me.did}" if bot_client.client.me else None
    ),
    "market": lambda: "market",
    "results": lambda: "results",
}


@app.get("/api/chicken/{name}")
async def chicken(name: str, refresh: bool = False):
    """Read-only proxy for phi's top chicken market surface.

    topchicken.cee.wtf serves no CORS headers, so the /market page can't
    fetch it from the browser — these three whitelisted reads pass through
    here instead (60s cache). trader is pinned to phi's own DID.
    """
    make_path = _CHICKEN_PATHS.get(name)
    if make_path is None:
        return JSONResponse({"error": "unknown resource"}, status_code=404)
    path = make_path()
    if path is None:
        return JSONResponse({"error": "not ready"}, status_code=503)

    now = time.monotonic()
    cached = _chicken_cache.get(name)
    if cached and now < cached[0] and not refresh:
        return JSONResponse(cached[1], headers={"Cache-Control": "no-store"})

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(
                f"{_CHICKEN_API}/{path}", headers={"Cache-Control": "no-cache"}
            )
            res.raise_for_status()
            data = res.json()
    except httpx.HTTPStatusError as e:
        return JSONResponse({"error": "upstream"}, status_code=e.response.status_code)
    except Exception as e:
        logger.warning(f"chicken proxy {name} failed: {e}")
        return JSONResponse({"error": "unreachable"}, status_code=502)

    _chicken_cache[name] = (now + _CHICKEN_CACHE_TTL, data)
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


@app.get("/api/atlas")
async def atlas():
    """phi's atlas — daily 2D map of every PDS record + TurboPuffer row,
    written by the phi-atlas Prefect flow. The fetch is cached in-process
    by the PDS record CID, so a hot endpoint with a stale atlas reuses the
    parsed JSON; a new atlas write invalidates automatically.
    """
    try:
        data = await get_atlas()
    except Exception as e:
        logger.warning(f"atlas fetch failed: {e}")
        return JSONResponse({"error": str(e)}, status_code=502)
    if data is None:
        return JSONResponse({"error": "no atlas record on PDS yet"}, status_code=404)
    return JSONResponse(data)


@app.get("/api/atlas/preview")
async def atlas_thumbnail():
    """The few kilobytes a thumbnail of the atlas needs; see `atlas_preview`."""
    try:
        data = await get_atlas()
    except Exception as e:
        logger.warning(f"atlas fetch failed: {e}")
        return JSONResponse({"error": str(e)}, status_code=502)
    if data is None:
        return JSONResponse({"error": "no atlas record on PDS yet"}, status_code=404)
    return JSONResponse(
        atlas_preview(data), headers={"Cache-Control": "public, max-age=300"}
    )


@app.get("/api/docket")
async def docket():
    """phi's daily promotion docket — 5-15 work-item candidates emitted by
    the `docket` Prefect flow after each atlas regeneration. Each candidate
    cites private evidence + nearby public anchors + a suggested action.
    Same record-CID-keyed cache pattern as /api/atlas.
    """
    try:
        data = await get_docket()
    except Exception as e:
        logger.warning(f"docket fetch failed: {e}")
        return JSONResponse({"error": str(e)}, status_code=502)
    if data is None:
        return JSONResponse({"error": "no docket record on PDS yet"}, status_code=404)
    return JSONResponse(data)


@app.get("/docket")
@app.get("/docket/")
async def legacy_docket(request: Request):
    return RedirectResponse(
        "/" + ("?" + request.url.query if request.url.query else ""), status_code=308
    )


@app.get("/api/research")
async def research():
    data = await get_docket()
    if data is None:
        return JSONResponse(
            {"error": "research questions unavailable"}, status_code=404
        )
    return JSONResponse(current_questions(data))


@app.get("/api/research/{question_id}")
async def research_question(question_id: str):
    question = archived_question(question_id)
    if question is None:
        return JSONResponse({"error": "question unavailable"}, status_code=404)
    return JSONResponse(question)


@operator.get("/api/cache")
async def cache_stability():
    """Prompt-cache behavior over the last N agent runs.

    Reads the provider's own `cache_read_tokens` / `cache_write_tokens`
    verdict per model request (bot/core/cache_stability.py) — the only way to
    tell whether the 1h tool/instruction cache and the 5m message cache are
    actually paying off, or whether something moved the cacheable prefix.
    """
    return JSONResponse(cache_monitor.summary())


@operator.get("/api/diagnostic/context")
@limiter.limit("6/minute")
async def diagnostic_context(request: Request):
    """Every prompt block rendered as a fresh scheduled run would see it
    right now — "if phi woke up this second, what would she read?"

    Stateless: same code path as a run's instruction pass, throwaway deps,
    nothing persisted. Blocks that fail report their error inline. Rate
    limited because several blocks hit the network (PDS, hub, turbopuffer).
    """
    poller = getattr(app.state, "poller", None)
    if poller is None:
        return JSONResponse({"error": "agent not started"}, status_code=503)
    blocks = await poller.handler.agent.render_context_preview()
    from datetime import UTC, datetime

    return JSONResponse(
        {
            "generated_at": datetime.now(UTC).isoformat(),
            "path": "scheduled (no notifications batch)",
            "total_chars": sum(b["chars"] for b in blocks),
            "blocks": blocks,
        }
    )


# Only an explicit operator request renders prompts and enumerates tools.
_context_budget: dict | None = None
_context_budget_lock = asyncio.Lock()


async def refresh_context_budget() -> dict | None:
    global _context_budget
    poller = getattr(app.state, "poller", None)
    if poller is None:
        return None
    async with _context_budget_lock:
        try:
            _context_budget = await poller.handler.agent.render_context_budget()
        except Exception as e:
            logger.warning(f"context budget failed: {type(e).__name__}: {e}")
        return _context_budget


async def context_catalog_loop() -> None:
    while True:
        await context_pipeline.refresh_catalog()
        await asyncio.sleep(300)


def _budget_response(budget: dict | None) -> JSONResponse:
    if budget is not None:
        return JSONResponse(budget)
    if getattr(app.state, "poller", None) is None:
        return JSONResponse({"error": "agent not started"}, status_code=503)
    return JSONResponse({"status": "on_demand"}, status_code=202)


@operator.get("/api/context/budget")
async def context_budget():
    """The last snapshot of the next run's context, weighed: model and
    window, every section with a token count, and the last real run's
    provider-reported usage. Cheap — a dict in memory. 202 ``computing``
    until the first operator request after restart.
    """
    return _budget_response(_context_budget)


@operator.post("/api/context/budget/refresh")
@limiter.limit("3/minute")
async def context_budget_refresh(request: Request):
    """Recompose and recount now, then answer with the new snapshot. This
    is the expensive path (every block, every MCP server, ~120 counting
    requests), so it is rate limited on its own.
    """
    return _budget_response(await refresh_context_budget())


_graph_cache_data: dict | None = None
_graph_cache_expires: float = 0.0
_GRAPH_CACHE_TTL = 60  # seconds


@app.get("/api/architecture")
async def architecture():
    """Reviewed relationships and source-derived structure of this release."""
    return await asyncio.to_thread(architecture_model)


@app.get("/api/tool-usage")
async def get_tool_usage():
    return await asyncio.to_thread(tool_usage_board)


@app.get("/api/etiquette")
async def get_etiquette_stats():
    """Classifier outcomes; excludes private drafts and revision notes."""
    return await asyncio.to_thread(etiquette_board)


@operator.get("/api/memory/people")
@limiter.limit("30/minute")
async def memory_people(request: Request):
    """Account handles only; no per-person memory queries or graph projection."""
    memory = NamespaceMemory(api_key=settings.turbopuffer_api_key)
    return await asyncio.to_thread(memory.list_user_handles)


@operator.get("/api/memory/graph")
@limiter.limit("10/minute")
async def memory_graph_data(request: Request):
    """Return graph nodes and edges as JSON."""
    global _graph_cache_data, _graph_cache_expires
    now = time.monotonic()
    if _graph_cache_data is not None and now < _graph_cache_expires:
        return JSONResponse(_graph_cache_data)

    try:
        memory = NamespaceMemory(api_key=settings.turbopuffer_api_key)
        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, memory.get_graph_data)
        _graph_cache_data = data
        _graph_cache_expires = now + _GRAPH_CACHE_TTL
        return JSONResponse(data)
    except Exception as e:
        logger.warning(f"memory graph failed: {e}")
        return JSONResponse(
            {"nodes": [], "edges": [], "error": str(e)}, status_code=500
        )


app.include_router(operator)
app.add_api_route("/music/{key}", music_post, methods=["GET", "HEAD"])

# --- frontend mount ---
#
# bot/web/ is a sveltekit project built with adapter-static. the build
# directory is copied into /app/web/ in the docker runtime stage. in dev,
# this directory may not exist (just run `bun run dev` separately and let
# vite proxy /api/* to the python server) — we mount conditionally so dev
# of the python side doesn't fail.
#
# routing layering:
#   1. all explicit @app.get/@app.post handlers above (api, control, health)
#   2. StaticFiles mount at "/" — serves each real
#      file under /app/web/* (assets, favicon)
#   3. 404 handler — for client-side routes (/feed, /mind, etc) that have
#      no corresponding file, falls back to index.html so the svelte
#      router takes over.
#
# the previous version registered an @app.get("/{full_path:path}") catch-all
# BEFORE the mount, which intercepted every request including JS assets and
# returned index.html with text/html content-type — browsers refuse to load
# js modules served as text/html, so the SPA never booted.

WEB_DIR = Path(settings.web_build_dir)
if WEB_DIR.is_dir():
    shell = (WEB_DIR / "index.html").read_text()

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/diagnostic", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/diagnostic/", methods=["GET", "HEAD"], include_in_schema=False)
    async def public_reading_page(request: Request):
        return reading_page(shell, request.url.path, context_pipeline.public_map())

    app.mount("/", CachedStaticFiles(directory=str(WEB_DIR), html=True), name="web")
    logger.info(f"frontend mounted from {WEB_DIR}")

    @app.exception_handler(404)
    async def spa_fallback(request: Request, exc):
        # Only fall back for browser navigation requests; api/health 404s
        # should still return JSON.
        path = request.url.path
        if path.startswith("/api/") or path == "/health":
            return JSONResponse({"error": "not found"}, status_code=404)
        return FileResponse(
            WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"}
        )
else:
    logger.warning(
        f"frontend build not found at {WEB_DIR} — only API routes will be served"
    )
