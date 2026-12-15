import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from atproto import Client, Session, SessionEvent
from atproto_client import exceptions as atproto_exceptions
from atproto_client import models

from bot.config import settings
from bot.core import identity
from bot.core.ops_log import record_local_write
from bot.core.rich_text import create_facets

logger = logging.getLogger("bot.atproto_client")

SESSION_FILE = Path(".session")

LOGIN_ATTEMPTS = 6
LOGIN_BACKOFF_BASE_SECONDS = 2.0


def _get_session_string() -> str | None:
    """Load session from disk if it exists."""
    try:
        if SESSION_FILE.exists():
            return SESSION_FILE.read_text(encoding="utf-8")
    except Exception as e:
        logger.warning(f"failed to load session: {e}")
    return None


def _session_pds(session_string: str | None) -> str | None:
    """The host a saved session was issued by, when the string says."""
    if not session_string:
        return None
    try:
        return Session.decode(session_string).pds_endpoint
    except ValueError:
        return None


def _save_session_string(session_string: str) -> None:
    """Save session to disk."""
    try:
        SESSION_FILE.write_text(session_string, encoding="utf-8")
        logger.debug("session saved to disk")
    except Exception as e:
        logger.warning(f"failed to save session: {e}")


def _on_session_change(event: SessionEvent, session: Session) -> None:
    """Handle session changes (creation and refresh)."""
    if event in (SessionEvent.CREATE, SessionEvent.REFRESH):
        logger.debug(f"session {event.value}, saving to disk")
        _save_session_string(session.export())


MAX_GRAPHEMES = 300


def _split_text(text: str, max_len: int = MAX_GRAPHEMES) -> list[str]:
    """Split text into chunks that fit within bluesky's grapheme limit.

    Prefers splitting at paragraph breaks, then sentence boundaries, then word boundaries.
    """
    if len(text) <= max_len:
        return [text]

    chunks = []
    remaining = text

    while remaining:
        if len(remaining) <= max_len:
            chunks.append(remaining)
            break

        # scan backwards from limit for best break point
        split_at = -1

        # prefer paragraph break (newline)
        for i in range(max_len - 1, max_len // 2, -1):
            if remaining[i] == "\n":
                split_at = i + 1
                break

        # then sentence boundary (.!?) followed by space or end
        if split_at < 0:
            for i in range(max_len - 1, max_len // 2, -1):
                if remaining[i] in ".!?" and (
                    i + 1 >= len(remaining) or remaining[i + 1] in " \n"
                ):
                    split_at = i + 1
                    break

        # then word boundary
        if split_at < 0:
            split_at = remaining.rfind(" ", 0, max_len)
            if split_at < max_len // 2:
                split_at = max_len  # hard break as last resort

        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()

    return chunks


class BotClient:
    def __init__(self):
        self.client = Client()
        self.client.on_session_change(_on_session_change)
        self._authenticated = False

    async def _login_with_retry(self, **kwargs) -> None:
        """Call client.login, retrying transport failures with exponential backoff.

        Startup exits on any authenticate() exception, and fly burns its
        restart budget in about two minutes, so a transient PDS/AppView
        timeout here has taken phi down for hours. Only NetworkError (which
        includes InvokeTimeoutError and 5xx responses) is retried;
        credential problems surface immediately.
        """
        for attempt in range(1, LOGIN_ATTEMPTS + 1):
            try:
                self.client.login(**kwargs)
                return
            except atproto_exceptions.NetworkError as e:
                if attempt == LOGIN_ATTEMPTS:
                    raise
                delay = LOGIN_BACKOFF_BASE_SECONDS**attempt
                logger.warning(
                    f"login attempt {attempt}/{LOGIN_ATTEMPTS} failed "
                    f"({type(e).__name__}); retrying in {delay:.0f}s"
                )
                await asyncio.sleep(delay)

    async def authenticate(self):
        """Sign in at her PDS, reusing the saved session if it was issued there.

        The PDS comes from her DID document. A session saved before an account
        move still authenticates at the old host, where the repository is
        deactivated, so it is discarded.
        """
        if self._authenticated:
            return

        session_string = _get_session_string()
        try:
            pds = await identity.pds_for_handle(settings.bluesky_handle)
        except Exception as e:
            if not session_string:
                raise
            logger.warning(
                f"could not resolve the PDS, trusting the saved session: {e}"
            )
        else:
            self.client.update_base_url(pds)
            saved = _session_pds(session_string)
            if saved and saved.rstrip("/") != pds:
                logger.warning(f"saved session is for {saved}, the account is on {pds}")
                SESSION_FILE.unlink(missing_ok=True)
                session_string = None

        if session_string:
            try:
                logger.info("reusing saved session")
                await self._login_with_retry(session_string=session_string)
                self._authenticated = True
                logger.info("session restored")
                return
            except atproto_exceptions.NetworkError:
                raise
            except Exception as e:
                logger.warning(f"failed to reuse session: {e}, creating new one")
                # Delete invalid session file
                if SESSION_FILE.exists():
                    SESSION_FILE.unlink()

        # Create new session if no valid session exists
        logger.info("creating new session")
        await self._login_with_retry(
            login=settings.bluesky_handle, password=settings.bluesky_password
        )
        self._authenticated = True
        logger.info("new session created")

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated

    @property
    def me(self):
        """Get current user profile"""
        return self.client.me

    async def get_notifications(
        self,
        limit: int = 50,
        *,
        cursor: str | None = None,
        priority: bool | None = None,
    ):
        """Fetch a notification page, including read and unread events."""
        await self.authenticate()
        return self.client.app.bsky.notification.list_notifications(
            params=models.AppBskyNotificationListNotifications.Params(
                limit=limit, cursor=cursor, priority=priority
            )
        )

    async def mark_notifications_seen(self, seen_at: str):
        """Mark notifications as seen up to a certain timestamp"""
        await self.authenticate()
        self.client.app.bsky.notification.update_seen({"seen_at": seen_at})

    async def thread_mute_state(self, uri: str) -> tuple[str, bool]:
        """Resolve a post's root and read its authenticated mute state."""
        if not uri.startswith("at://") or "/app.bsky.feed.post/" not in uri:
            raise ValueError("provide a Bluesky post AT-URI")
        await self.authenticate()
        response = await asyncio.to_thread(
            self.client.app.bsky.feed.get_post_thread, {"uri": uri, "depth": 0}
        )
        if not isinstance(response.thread, models.AppBskyFeedDefs.ThreadViewPost):
            raise ValueError("thread is unavailable")  # noqa: TRY004 - bad upstream data; callers catch ValueError
        post = response.thread.post
        record = post.record
        if not isinstance(record, models.AppBskyFeedPost.Record):
            raise ValueError("thread record is not a post")  # noqa: TRY004 - bad upstream data; callers catch ValueError
        root = record.reply.root.uri if record.reply else post.uri
        if root != post.uri:
            response = await asyncio.to_thread(
                self.client.app.bsky.feed.get_post_thread, {"uri": root, "depth": 0}
            )
            if not isinstance(response.thread, models.AppBskyFeedDefs.ThreadViewPost):
                raise ValueError("thread root is unavailable")
            post = response.thread.post
        if post.viewer is None or post.viewer.thread_muted is None:
            raise ValueError("authenticated thread mute state is unavailable")
        return root, post.viewer.thread_muted

    async def require_unmuted_thread(
        self, uri: str, *, newly_created: bool = False
    ) -> None:
        """Check fresh state at delivery, including work queued before a mute."""
        for attempt in range(5 if newly_created else 1):
            try:
                _, muted = await self.thread_mute_state(uri)
                break
            except Exception:
                if not newly_created or attempt == 4:
                    raise
                await asyncio.sleep(2**attempt)
        if muted:
            raise ValueError("thread is muted; leave it alone without a closing reply")

    async def create_post(
        self,
        text: str,
        reply_to=None,
        allowed_handles: set[str] | None = None,
        embed: models.AppBskyEmbedImages.Main
        | models.AppBskyEmbedRecord.Main
        | models.AppBskyEmbedRecordWithMedia.Main
        | None = None,
    ):
        """Create a new post or reply. Splits long text into a self-reply thread.

        *allowed_handles* controls which @mentions become notification-sending
        facets.  Pass the set of handles who consented to interaction (e.g.
        the message author + the bot owner).  ``None`` = no filtering (all
        mentions become facets, legacy behaviour for the ``post`` tool).
        """
        await self.authenticate()

        if len(text) <= 300:
            facets = [
                models.AppBskyRichtextFacet.Main.model_validate(f)
                for f in create_facets(text, self.client, allowed_handles)
            ]
            if reply_to:
                await self.require_unmuted_thread(reply_to.root.uri)
                result = self.client.send_post(
                    text=text,
                    reply_to=reply_to,
                    facets=facets,
                    embed=embed or None,
                )
            else:
                result = self.client.send_post(
                    text=text, facets=facets, embed=embed or None
                )
            record_local_write(result.uri)
            return result

        chunks = _split_text(text)
        root_ref = reply_to.root if reply_to else None
        last_result = None

        for i, chunk in enumerate(chunks):
            facets = [
                models.AppBskyRichtextFacet.Main.model_validate(f)
                for f in create_facets(chunk, self.client, allowed_handles)
            ]

            if i == 0:
                if reply_to:
                    await self.require_unmuted_thread(reply_to.root.uri)
                last_result = self.client.send_post(
                    text=chunk,
                    reply_to=reply_to,
                    facets=facets,
                    embed=embed or None,
                )
                if root_ref is None:
                    root_ref = models.ComAtprotoRepoStrongRef.Main(
                        uri=last_result.uri, cid=last_result.cid
                    )
            else:
                assert last_result is not None
                assert root_ref is not None
                parent_ref = models.ComAtprotoRepoStrongRef.Main(
                    uri=last_result.uri, cid=last_result.cid
                )
                thread_ref = models.AppBskyFeedPost.ReplyRef(
                    parent=parent_ref, root=root_ref
                )
                try:
                    await self.require_unmuted_thread(
                        root_ref.uri, newly_created=reply_to is None
                    )
                except Exception as error:
                    raise ValueError(
                        f"partial publication: {i} part(s) already sent; last post "
                        f"{last_result.uri}. Remaining parts stopped because thread "
                        "state could not be confirmed unmuted. Do not resend the "
                        "whole draft; inspect the published posts first."
                    ) from error
                last_result = self.client.send_post(
                    text=chunk, reply_to=thread_ref, facets=facets
                )
            if last_result:
                record_local_write(last_result.uri)

        return last_result

    async def get_thread(self, uri: str, depth: int = 10):
        """Get a thread by URI"""
        await self.authenticate()
        return self.client.app.bsky.feed.get_post_thread(
            params={"uri": uri, "depth": depth}
        )

    async def replace_post_text(
        self, uri: str, cid: str, original: dict, text: str
    ) -> str:
        """Commit against the reviewed version and confirm indexing before reporting success."""
        await self.authenticate()
        me = self.client.me
        if not me or not uri.startswith(f"at://{me.did}/app.bsky.feed.post/"):
            return "Only your own posts can be edited."
        await self.require_unmuted_thread(uri, newly_created=True)
        view = await self.get_posts([uri])
        post = next((p for p in view.posts if p.uri == uri and p.cid == cid), None)
        if (
            not post
            or getattr(post, "edited_at", None)
            or getattr(post, "editedAt", None)
        ):
            return "Original version no longer available for editing."
        now = datetime.now(UTC)
        if now >= datetime.fromisoformat(post.indexed_at) + timedelta(minutes=5):
            return "Edit window closed."
        if (created := post.author.created_at) and now < datetime.fromisoformat(
            created
        ) + timedelta(days=7):
            return "Account too new for editing."
        result = await asyncio.to_thread(
            self.client.com.atproto.repo.put_record,
            {
                "repo": me.did,
                "collection": "app.bsky.feed.post",
                "rkey": uri.rsplit("/", 1)[-1],
                "record": {**original, "text": text},
                "swap_record": cid,
            },
        )
        record_local_write(uri)
        for _ in range(15):
            await asyncio.sleep(1)
            posts = await self.get_posts([uri])
            if any(
                p.uri == uri and p.cid == result.cid and p.record.text == text
                for p in posts.posts
            ):
                return f"edited: {uri}\ncid: {result.cid}"
        return f"Edit unconfirmed by Bluesky for {uri}. Check version history before further action."

    async def get_posts(self, uris: list[str]):
        """Get multiple posts by URIs"""
        await self.authenticate()
        return self.client.app.bsky.feed.get_posts(params={"uris": uris})

    async def like_post(self, uri: str, cid: str):
        """Like a post"""
        await self.authenticate()
        result = self.client.like(uri=uri, cid=cid)
        record_local_write(result.uri)
        return result

    async def repost(self, uri: str, cid: str):
        """Repost a post"""
        await self.authenticate()
        result = self.client.repost(uri=uri, cid=cid)
        record_local_write(result.uri)
        return result

    async def get_own_posts(self, limit: int = 10):
        """Fetch the bot's own recent posts (top-level only, no replies)."""
        await self.authenticate()
        assert self.client.me is not None
        response = self.client.app.bsky.feed.get_author_feed(
            params={
                "actor": self.client.me.did,
                "limit": limit,
                "filter": "posts_no_replies",
            }
        )
        return response.feed

    async def get_own_likes(self, limit: int = 25):
        """Fetch posts the bot has liked, newest first, using its own account."""
        await self.authenticate()
        assert self.client.me is not None
        response = self.client.app.bsky.feed.get_actor_likes(
            params={"actor": self.client.me.did, "limit": limit}
        )
        return response.feed

    async def search_posts_raw(self, params: dict) -> dict:
        """searchPosts as the appview's JSON, unmodelled. the SDK's response
        model rejects any embed type newer than its lexicons (gallery embeds
        broke every search that hit one on 2026-09-03); a dict never does."""
        await self.authenticate()
        model = models.AppBskyFeedSearchPosts.Params.model_validate(params)
        response = self.client.invoke_query(
            "app.bsky.feed.searchPosts",
            params=model,
            output_encoding="application/json",
        )
        if not isinstance(response.content, dict):
            raise ValueError("searchPosts returned a non-object response")  # noqa: TRY004 - bad upstream data; callers catch ValueError
        return response.content

    async def get_timeline(self, limit: int = 25):
        """Fetch the 'following' timeline feed."""
        await self.authenticate()
        return self.client.app.bsky.feed.get_timeline(params={"limit": limit})

    async def get_feed(self, feed_uri: str, limit: int = 25):
        """Fetch posts from a custom feed by AT-URI."""
        await self.authenticate()
        return self.client.app.bsky.feed.get_feed(
            params={"feed": feed_uri, "limit": limit}
        )

    async def follow_user(self, handle: str) -> tuple[str, str]:
        """Resolve handle to DID and create a follow record. Returns (did, record URI)."""
        await self.authenticate()
        resolved = self.client.resolve_handle(handle)
        response = self.client.follow(resolved.did)
        record_local_write(response.uri)
        return resolved.did, response.uri

    def _access_jwt(self) -> str | None:
        return getattr(getattr(self.client, "_session", None), "access_jwt", None)

    async def subscribe_activity(self, handle: str, replies: bool) -> None:
        """Set a bsky activity subscription: the account's new posts, and with
        replies also its replies, arrive as `subscribed-post` notifications.
        The bot must already follow the account."""
        await self.authenticate()
        did = self.client.resolve_handle(handle).did
        # not in this atproto SDK version yet — raw XRPC procedure with
        # the session JWT, sent to our PDS (it proxies to the AppView)
        jwt = self._access_jwt()
        pds = await identity.pds_for_handle(settings.bluesky_handle)
        if not jwt:
            raise RuntimeError("no session JWT for activity subscription")
        async with httpx.AsyncClient(timeout=15) as http:
            r = await http.post(
                f"{pds}/xrpc/app.bsky.notification.putActivitySubscription",
                headers={"Authorization": f"Bearer {jwt}"},
                json={
                    "subject": did,
                    "activitySubscription": {"post": True, "reply": replies},
                },
            )
            r.raise_for_status()

    async def get_following(self, limit: int = 100):
        """Get accounts the bot is following."""
        await self.authenticate()
        assert self.client.me is not None
        return self.client.app.bsky.graph.get_follows(
            params={"actor": self.client.me.did, "limit": limit}
        )


bot_client: BotClient = BotClient()


# --- self-identity block (cached) ---

_identity_block_cache: str | None = None


async def get_identity_block() -> str:
    """Build phi's self-identity block for the system prompt.

    Resolves the PDS endpoint from the DID document via the PLC directory
    on first call, then caches for the lifetime of the process. Phi's PDS
    doesn't change between deploys, so a process-lifetime cache is fine.

    The block prevents phi from confusing its own infrastructure with the
    operator's — a real failure mode caught when phi wrote a blog post
    claiming its memory lived on `pds.zzstoatzz.io` (the operator's PDS,
    not phi's).
    """
    global _identity_block_cache
    cached = _identity_block_cache
    if cached is not None:
        return cached

    await bot_client.authenticate()
    handle = settings.bluesky_handle
    me = bot_client.client.me
    did = me.did if me else "unknown"

    pds: str | None = None
    if did != "unknown":
        try:
            pds = await identity.pds_for(did)
        except ValueError as e:
            logger.warning(f"failed to resolve pds endpoint: {e}")

    lines = [
        "[YOUR INFRASTRUCTURE]",
        f"handle: @{handle}",
        f"did: {did}",
    ]
    if pds:
        lines.append(f"pds: {pds}")
    if settings.phi_revision:
        lines.append(f"source: zzstoatzz.io/bot @ {settings.phi_revision}")

    block = "\n".join(lines)
    _identity_block_cache = block
    logger.info(f"identity block built: {handle} / {did} / {pds or 'unknown pds'}")
    return block
