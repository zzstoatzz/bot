"""Full personality revisions on Phi's PDS; newest TID is the active version."""

from atproto_client.models.utils import get_model_as_dict

from bot.core.atproto_client import BotClient

COLLECTION = "io.zzstoatzz.phi.personality"
MAX_CHARS = 6000


async def read_personality(client: BotClient, fallback: str) -> str:
    """Read once per run. The repository file seeds an empty collection only.

    Errors propagate: a failed read must not silently restore an old personality.
    The run's instruction memo keeps this version fixed through its tool loop.
    """
    await client.authenticate()
    assert client.client.me is not None
    # Some PDS implementations ignore the deprecated reverse flag. Walk all
    # pages and select by TID explicitly, rather than treating page one as newest.
    latest = None
    cursor = None
    seen = set()
    while True:
        result = client.client.com.atproto.repo.list_records(
            params={
                "repo": client.client.me.did,
                "collection": COLLECTION,
                "limit": 100,
                **({"cursor": cursor} if cursor else {}),
            }
        )
        for record in result.records:
            if latest is None or record.uri > latest.uri:
                latest = record
        cursor = getattr(result, "cursor", None)
        if not result.records or not cursor:
            break
        if cursor in seen:
            raise ValueError("Personality pagination did not advance")
        seen.add(cursor)
    if latest is None:
        return fallback
    value = get_model_as_dict(latest.value)
    text = value.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHARS:
        raise ValueError("The latest personality revision has invalid text")
    return text
