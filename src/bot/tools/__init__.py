"""Tool registration for phi agent."""

from bot.tools._helpers import PhiDeps, _check_services_impl


def register_all(agent):
    """Register all tools on the agent."""
    from bot.tools import (
        atlas,
        bio,
        blog,
        bluesky,
        commons,
        etiquette,
        feeds,
        friction,
        goals,
        images,
        media,
        memory,
        notebook,
        operator_reports,
        personality,
        relay_eval,
        search,
        self_record,
        topchicken,
        traces,
        typeahead,
        workflows,
        xrpc,
    )

    operator_reports.register(agent)
    etiquette.register(agent)
    memory.register(agent)
    notebook.register(agent)
    search.register(agent)
    feeds.register(agent)
    friction.register(agent)
    bluesky.register(agent)
    commons.register(agent)
    relay_eval.register(agent)
    bio.register(agent)
    self_record.register(agent)
    personality.register(agent)
    blog.register(agent)
    goals.register(agent)
    images.register(agent)
    atlas.register(agent)
    media.register(agent)
    topchicken.register(agent)
    traces.register(agent)
    typeahead.register(agent)
    workflows.register(agent)
    xrpc.register(agent)


__all__ = ["PhiDeps", "_check_services_impl", "register_all"]
