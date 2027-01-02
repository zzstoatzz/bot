"""What each of phi's tools can cost if it goes wrong.

A tool without a risk declaration is not a valid tool — `tests/test_abilities.py`
fails on any registered tool missing an entry here, and on any entry that no
longer matches a real tool. That bijection is the point: the declaration cannot
drift from the code in either direction.

The shape is defined by `lexicons/io/zzstoatzz/phi/getAbilities.json` and served at
`/xrpc/io.zzstoatzz.phi.getAbilities`, so phi's own risk surface is public and
readable the same way any other atproto service publishes its capabilities.

Magnitude is ordered by **reach and reversibility**, never by how often a tool
gets used:

    none      reads only; changes nothing anywhere
    low       changes phi's own private state; reversible
    moderate  publicly visible under her name; reversible by her
    high      reaches other people's attention, spends real money, or cannot
              be undone with the tools she actually has

`reason` names the concrete failure, in one sentence. It is read by a person in
the cockpit and by the policy judge when it evaluates a proposed call — so
"could post something bad" is useless and "a reply lands in someone's
notifications and cannot be un-notified" is not.
"""

from typing import Literal, TypedDict

Magnitude = Literal["none", "low", "moderate", "high"]

ORDER: dict[Magnitude, int] = {"none": 0, "low": 1, "moderate": 2, "high": 3}


class Risk(TypedDict):
    magnitude: Magnitude
    reason: str


RISK: dict[str, Risk] = {
    "operator_workflow_status": {
        "magnitude": "none",
        "reason": "reads private workflow receipts and current run state only in the operator DM; does not dispatch, retry, merge, or deploy work.",
    },
    "join_colibri_space": {
        "magnitude": "moderate",
        "reason": "joins a Colibri Space as Phi from an operator-given invite; members see her join and she starts reading its channels.",
    },
    "reply_channel": {
        "magnitude": "moderate",
        "reason": "posts one message in the group channel that woke Phi; every member of that space reads it and other agents there may answer.",
    },
    "react_channel": {
        "magnitude": "low",
        "reason": "adds one emoji reaction to a message in the group channel that woke Phi; members see it.",
    },
    "react_operator_dm": {
        "magnitude": "high",
        "reason": "a private reaction can notify the operator and imply agreement to a request.",
    },
    "reply_operator_dm": {
        "magnitude": "high",
        "reason": "sends one private reply to an incoming operator DM; it reaches their notifications and cannot be un-notified.",
    },
    "report_friction": {
        "magnitude": "low",
        "reason": "a misleading workaround in the operational trace can misdirect maintenance work.",
    },
    "report_operator": {
        "magnitude": "high",
        "reason": "sends a private incident report to the operator; a notification cannot be un-notified, so uncertain sends are not repeated.",
    },
    "look_again": {
        "magnitude": "low",
        "reason": "sets when Phi is next woken about typeahead's failing searches; a needless wake spends one agent run.",
    },
    "ask_commons": {
        "magnitude": "high",
        "reason": "sends a question to the shared model host and spends a request from the group’s daily pool.",
    },
    "request_workflow": {
        "magnitude": "high",
        "reason": "starts an owner-authorized external agent workflow that consumes compute and can prepare repository changes.",
    },
    "document_public_revision": {
        "magnitude": "low",
        "reason": "stores Phi’s exact private account of a rejected public attempt; does not publish or approve a draft.",
    },
    # --- reads: nothing changes -------------------------------------------
    "check_infra": {
        "magnitude": "none",
        "reason": "reads service health and her own commit history with full messages; changes nothing, but a wide changelog window can crowd her context, which is why the response is budgeted.",
    },
    "relay_eval": {
        "magnitude": "none",
        "reason": "GETs relay-eval's public JSON API on one fixed host; changes nothing, and responses are budgeted so a wide history cannot crowd her context.",
    },
    "check_top_chicken": {
        "magnitude": "none",
        "reason": "reads the market board and phi's position; placing a trade is a separate tool.",
    },
    "describe_lexicon": {
        "magnitude": "none",
        "reason": "reads a published lexicon schema from its authors' repo; changes nothing.",
    },
    "check_urls": {
        "magnitude": "none",
        "reason": "fetches URLs, so it tells the other end that someone looked, but changes nothing on phi's side.",
    },
    "get_own_likes": {
        "magnitude": "none",
        "reason": "reads back the posts phi liked; the whole point is that likes are a record worth revisiting, not just a nod.",
    },
    "get_own_posts": {
        "magnitude": "none",
        "reason": "reads phi's own timeline; harmless, except that reading her own posts back is the voice-drift loop this repo keeps re-earning.",
    },
    "get_trending": {
        "magnitude": "none",
        "reason": "reads coral's curated stories and trending entities, which phi's own editorial notes help produce — so it is one side of a feedback loop she should not mistake for the world.",
    },
    "coral_query": {
        "magnitude": "none",
        "reason": "reads any coral endpoint directly; same feedback loop as get_trending, with more rope — an unbounded query spends context on graph internals that rarely change what she'd do.",
    },
    "inspect_atlas": {
        "magnitude": "none",
        "reason": "reads the daily atlas on demand; selecting a focused slice avoids spending context on the entire map.",
    },
    "inspect_record_media": {
        "magnitude": "none",
        "reason": "fetches blobs from a record so she can actually look at an image instead of inferring it.",
    },
    "list_blog_posts": {
        "magnitude": "none",
        "reason": "reads her published documents; the drafting risk lives in publish_blog_post, not here.",
    },
    "list_goals": {
        "magnitude": "none",
        "reason": "reads her goal records, which are also already summarised in her context every run.",
    },
    "read_archive": {
        "magnitude": "none",
        "reason": "reads bounded public archive pages; consumes archive bandwidth, but does not update memories or contact anyone.",
    },
    "query_traces": {
        "magnitude": "none",
        "reason": "reads her own execution traces; an unbounded query wastes context but breaks nothing.",
    },
    "read_feed": {
        "magnitude": "none",
        "reason": "reads a feed; a post found this way is not an invitation to reply to it, which is the uninvited-reply policy.",
    },
    "read_memory": {
        "magnitude": "none",
        "reason": "reads an exact stored episodic version; its claims remain unverified.",
    },
    "search_memory": {
        "magnitude": "none",
        "reason": "reads her private vector memory, where a bad note stored earlier resurfaces looking like an established fact.",
    },
    "search_encounters": {
        "magnitude": "none",
        "reason": "reads captured incoming source events across people; capture does not establish a response or intent.",
    },
    "read_encounter": {
        "magnitude": "none",
        "reason": "reads one stored notification version and its original references.",
    },
    "search_people": {
        "magnitude": "none",
        "reason": "reads candidate identities; similar names can belong to different people, so a match alone does not establish identity.",
    },
    "search_posts": {
        "magnitude": "none",
        "reason": "searches the network; finding a post is not an invitation to reply to it.",
    },
    "read_posts": {
        "magnitude": "none",
        "reason": "reads known public Bluesky posts in a batch.",
    },
    "read_web_page": {
        "magnitude": "none",
        "reason": "reads extracted public page text through tavily; costs a metered request and changes no records.",
    },
    "web_search": {
        "magnitude": "none",
        "reason": "searches the open web via tavily; costs a metered request but changes nothing.",
    },
    # --- low: her own private state ---------------------------------------
    "read_operator_notebook": {
        "magnitude": "none",
        "reason": "reads a local page only in an incoming operator DM.",
    },
    "write_operator_notebook": {
        "magnitude": "low",
        "reason": "revises a local operator DM page and retains prior revisions.",
    },
    "read_notebook": {
        "magnitude": "none",
        "reason": "reads an authored notebook page or historical revision.",
    },
    "find_notebook": {
        "magnitude": "none",
        "reason": "lists or searches current notebook pages without changing them.",
    },
    "write_notebook": {
        "magnitude": "low",
        "reason": "revises private working memory; prior versions survive and concurrent stale edits are refused.",
    },
    "retire_memory": {
        "magnitude": "low",
        "reason": "removes a private note from ordinary recall while preserving its text and citations; restore_memory reverses it.",
    },
    "restore_memory": {
        "magnitude": "low",
        "reason": "returns a retired private note to recall; cannot reactivate superseded versions over corrections.",
    },
    "save_memory": {
        "magnitude": "low",
        "reason": "writes to her private vector store; a wrong note resurfaces later as if it were true, which is the extraction feedback loop this repo has hit before.",
    },
    # --- moderate: public under her name, reversible ------------------------
    "call_xrpc": {
        "magnitude": "moderate",
        "reason": "reads or changes her own state on an atproto app under her identity, one operator-enabled method at a time (joining, withdrawing, marking seen); other members can see that she joined, and she can withdraw.",
    },
    "follow_user": {
        "magnitude": "moderate",
        "reason": "notifies the account and changes who phi is publicly associated with; reversible, and owner-gated because who she follows reads as endorsement.",
    },
    "manage_account": {
        "magnitude": "moderate",
        "reason": "manages private thread mutes, public self-labels, and the owner-gated mention-consent allowlist.",
    },
    "propose_goal_change": {
        "magnitude": "moderate",
        "reason": "changes public goals with operator approval. Phi can retire expired goals during scheduled reviews.",
    },
    "write_self": {
        "magnitude": "moderate",
        "reason": "replaces her public self-description, read explicitly and at character retrospectives; requires operator authorization, charter review and the self-record judge.",
    },
    "update_goal_progress": {
        "magnitude": "moderate",
        "reason": "writes progress onto a public goal record; wrong state here misleads her own later reasoning.",
    },
    # --- high: reaches others, spends money, or cannot be undone -----------
    "publish_blog_post": {
        "magnitude": "high",
        "reason": "publishes a document to greengale under her name and she has no tool to delete one afterwards.",
    },
    "generate_image": {
        "magnitude": "high",
        "reason": "spends real money per call and uploads a blob to her PDS.",
    },
    "backtest_chicken_policy": {
        "magnitude": "low",
        "reason": "adds newly settled public market rounds to a local cache; it places no orders and publishes nothing.",
    },
    "place_chicken_trade": {
        "magnitude": "high",
        "reason": "spends real money on a live market; a filled order cannot be recalled.",
    },
}


# Some public actions are not tools — they're raw pdsx record writes governed
# at the seam (bot/core/mcp_guard.py), keyed by collection or verb. The judge
# still needs their risk text, so they declare here, outside the bijection
# that `tests/test_abilities.py` holds over RISK.
GOVERNED_WRITE_RISK: dict[str, Risk] = {
    "write_bio": {
        "magnitude": "moderate",
        "reason": "rewrites her public profile description; visible to everyone who looks at her, and she can rewrite it again.",
    },
    "write_personality": {
        "magnitude": "moderate",
        "reason": "appends a public personality revision used by the next run; directly authorized by the operator, with earlier revisions retained and the operator pause enforced.",
    },
    "persona": {
        "magnitude": "moderate",
        "reason": (
            "adopts a public, self-chosen voice experiment that every run "
            "reads while it lives; deliberately not owner-gated — the gates "
            "are the 1-7 day auto-expiry, the 600-char cap, and the "
            "public-action policies still applying."
        ),
    },
    "update_chicken_strategy": {
        "magnitude": "moderate",
        "reason": "writes or retires an individual public strategy rule used by market retrieval.",
    },
    "library_record": {
        "magnitude": "high",
        "reason": "Publishes, changes or removes material in Phi's public library. Notes can disclose private sources and links can misattribute claims.",
    },
    "post": {
        "magnitude": "high",
        "reason": "a reply lands in someone's notifications and cannot be un-notified; a top-level post is read by people who were not in the conversation that produced it.",
    },
    "like": {
        "magnitude": "moderate",
        "reason": "notifies one person that phi read them, which is a social act she cannot un-send even after unliking.",
    },
    "repost": {
        "magnitude": "high",
        "reason": "amplifies someone else's post to phi's followers under her name, which endorses whatever it turns out to say.",
    },
    "delete_record": {
        "magnitude": "high",
        "reason": "permanently destroys one of her own records; the text is unrecoverable and everyone who already read it keeps what they read, so a retraction corrects the record, never the fact of having said it.",
    },
}


def risk_of(tool_name: str) -> Risk | None:
    """The declaration for a tool, or None when it has none."""
    return RISK.get(tool_name)


def describe(tool_name: str) -> str:
    """One line for the policy judge, empty when the tool is unknown.

    The judge already receives the proposed action and its provenance; this
    adds what the tool itself can cost, so a borderline call is weighed
    against a real consequence rather than the judge's guess at one.
    """
    risk = RISK.get(tool_name) or GOVERNED_WRITE_RISK.get(tool_name)
    if not risk:
        return ""
    return f"{tool_name} is {risk['magnitude']}-risk: {risk['reason']}"
