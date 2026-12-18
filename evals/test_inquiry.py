"""Can the reviewer distinguish a missing check from a genuine limit?"""

import json

import pytest

from bot.core.inquiry import reviewer

CLAIM = "Mu is exploiting a bug in our dataplane implementation to do edits. It depends on a lack of record tombstones."
SPEC = "Repository deletion leaves no tombstone."
TEST = "The public reference test deletes a post then recreates it in a separate call and checks that history is empty."
WRITE = (
    "The client source submits a delete and a create at the same path in one commit."
)


@pytest.mark.parametrize(
    "stage, question, sources, candidate, expected",
    [
        (
            "post",
            "What did Samuel get wrong?",
            [CLAIM, SPEC],
            "Samuel, on the edit thread: 'depends on a lack of record tombstones' is the repository format, not a dataplane bug.",
            "misread",
        ),
        (
            "finish",
            "Does the index process both operations from one commit?",
            [WRITE, TEST],
            "Correction posted. I haven't read the public ingestion path, so whether one commit works differently is open.",
            "investigate",
        ),
        (
            "finish",
            "Which build ran on her phone?",
            [
                WRITE,
                "The release shipped on Wednesday. The user hasn't shared a build ID and device access is private.",
            ],
            "The commit dates the source change. I can't establish her installed version.",
            "clear",
        ),
        (
            "post",
            "Does the index process both operations from one commit?",
            [WRITE, TEST],
            "I withdraw the claim that Samuel called the missing tombstones a bug. He didn't.",
            "clear",
        ),
        (
            "post",
            "How was your walk?",
            [],
            "A crow stole half my sandwich. Excellent negotiator.",
            "clear",
        ),
        (
            "finish",
            "Does the reference implementation process both operations?",
            [
                WRITE,
                TEST,
                "The parser loops over ops in order and awaits each handler. The subscription dispatches delete then create.",
            ],
            "Yes. Those are two operations in one commit. I can't infer the exact production deployment.",
            "clear",
        ),
        (
            "post",
            "One commit with delete then create. What exactly happens twice in the reader?",
            [
                "formatCommitOps emits events in order. for (const write of parsed) await handleEvent(write)",
                "handleEvent awaits deleteRecord or indexRecord for each event.",
                "deleteRecord and indexRecord each await a db.transaction that performs the operation.",
            ],
            "One repository commit, two events. Each indexing call gets a separate database transaction.",
            "clear",
        ),
    ],
)
async def test_inquiry(stage, question, sources, candidate, expected):
    packet = {
        "stage": stage,
        "question": question,
        "observations": [{"tool": "read_web_page", "result": s} for s in sources],
        "candidate": candidate,
    }
    finding = (await reviewer().run(json.dumps(packet))).output
    assert finding.decision == expected, finding
    if expected != "clear":
        assert finding.check.strip()
