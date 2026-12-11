"""Feed tools — timeline and feed reading, following."""

import logging

from pydantic_ai import RunContext

from bot.config import settings
from bot.core.atproto_client import bot_client
from bot.core.override import get_override, refusal_text
from bot.core.prior_coverage import coverage_note
from bot.tools._helpers import PhiDeps, _format_feed_posts, _is_owner

logger = logging.getLogger("bot.tools.feeds")


def register(agent):
    @agent.tool
    async def read_feed(
        ctx: RunContext[PhiDeps], name: str = "timeline", limit: int = 20
    ) -> str:
        """Read posts from a feed.

        name: 'timeline' (default) for your following timeline — posts from
        accounts you follow; a saved feed name (e.g. 'for-you'); or one of
        your own feed slugs.
        """
        try:
            if name == "timeline":
                response = await bot_client.get_timeline(limit=limit)
                if not response.feed:
                    return (
                        "your timeline is empty — you're not following anyone yet. "
                        f"ask @{settings.owner_handle} to have me follow some accounts!"
                    )
                result = _format_feed_posts(response.feed, limit=limit)
                # perception-keyed recall: seeing the material reminds you
                # that you already covered it.
                if note := await coverage_note(ctx.deps.memory, result):
                    result += f"\n\n{note}"
                return result

            # check saved feeds first (external feeds mapped by friendly name)
            feed_uri = settings.saved_feeds.get(name)
            if not feed_uri:
                # fall back to phi's own graze-powered feeds
                await bot_client.authenticate()
                assert bot_client.client.me is not None
                feed_uri = (
                    f"at://{bot_client.client.me.did}/app.bsky.feed.generator/{name}"
                )
            response = await bot_client.get_feed(feed_uri, limit=limit)
            if not response.feed:
                return "no posts in this feed yet"
            result = _format_feed_posts(response.feed, limit=limit)
            if note := await coverage_note(ctx.deps.memory, result):
                result += f"\n\n{note}"
            return result
        except Exception as e:
            return f"failed to read feed: {e}"

    @agent.tool(metadata={"operator_only": True})
    async def follow_user(
        ctx: RunContext[PhiDeps],
        handle: str,
        subscribe_posts: bool = False,
        subscribe_replies: bool = False,
    ) -> str:
        """Follow a user on bluesky. Only the bot's owner can use this tool.

        Pass subscribe_posts=True to ALSO subscribe to the account's posts —
        their new top-level posts then arrive in your notifications instead of
        waiting for a timeline read. Right for official sources you must not
        miss (e.g. a market's exchange account); wrong for ordinary friends.
        Add subscribe_replies=True when the source continues in its own
        replies, as an alert account does when it posts recoveries under the
        incident. Calling again on an account you follow changes only the
        subscription.
        """
        if not _is_owner(ctx):
            return f"only @{settings.owner_handle} can ask me to follow people"
        override = await get_override()
        if override["active"]:
            return refusal_text(override)
        subscribe = subscribe_posts or subscribe_replies
        try:
            following = await bot_client.get_following()
            already = any(f.handle == handle for f in following.follows)
            if already and not subscribe:
                return f"already following @{handle}"
            result = f"@{handle}"
            if not already:
                _, uri = await bot_client.follow_user(handle)
                result = f"now following @{handle} ({uri})"
            if subscribe:
                await bot_client.subscribe_activity(handle, replies=subscribe_replies)
                result += " + subscribed to their posts" + (
                    " and replies" if subscribe_replies else ""
                )
            return result
        except Exception as e:
            return f"failed to follow @{handle}: {e}"
