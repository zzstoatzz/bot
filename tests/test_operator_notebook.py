import asyncio

import pytest
from pydantic_ai import Agent, RunContext, RunUsage
from pydantic_ai.models.test import TestModel

from bot.config import settings
from bot.core.export_guard import Permissioned, needs_review
from bot.memory import notebook
from bot.tools import operator_notebook
from bot.tools._helpers import PhiDeps


@pytest.fixture
def tools(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "operator_notebook_path", str(tmp_path / "dm.db"))
    monkeypatch.setattr(settings, "memory_notebook_path", str(tmp_path / "shared.db"))
    agent = Agent()
    operator_notebook.register(agent)
    return agent._function_toolset


def dm():
    return RunContext(
        deps=PhiDeps(
            settings.owner_handle,
            private_message_id="incoming",
            private_message_context="conversation",
        ),
        model=TestModel(),
        usage=RunUsage(),
    )


@pytest.mark.parametrize(
    "missing", ["author_handle", "private_message_id", "private_message_context"]
)
async def test_hidden_and_denied_even_if_called_directly(tools, missing, tmp_path):
    ctx = dm()
    setattr(ctx.deps, missing, "")
    assert not await tools.get_tools(ctx)
    assert await operator_notebook.orientation(ctx.deps) == ""
    assert (
        await tools.tools["read_operator_notebook"].function(ctx, "index")
        == operator_notebook.DENIED
    )
    assert (
        await tools.tools["write_operator_notebook"].function(ctx, "index", "secret", 0)
        == operator_notebook.DENIED
    )
    assert not (tmp_path / "dm.db").exists()


async def test_separate_indices_and_export_review(tools):
    await notebook.write_page("index", "shared", 0)
    ctx = dm()
    assert set(await tools.get_tools(ctx)) == {
        "read_operator_notebook",
        "write_operator_notebook",
    }
    write = tools.tools["write_operator_notebook"].function
    read = tools.tools["read_operator_notebook"].function
    assert "write_operator_notebook" in await operator_notebook.orientation(ctx.deps)
    assert '"status": "ok"' in await write(ctx, "index", "secret", 0)
    await write(ctx, "plans", "other secret", 0)
    later = dm()
    await notebook.orientation(later.deps.run_cache)
    assert "Read the current" in await write(later, "index", "oops", 1)
    index = await operator_notebook.orientation(later.deps)
    assert "secret" in index and "other secret" not in index
    assert "other secret" in await read(later, "plans")
    assert "secret" not in await notebook.orientation()
    assert not (await notebook.find_pages("secret"))["pages"]
    loaded = later.deps.permissioned
    assert len(loaded) == 2
    assert needs_review("post", loaded, mutation=True) == loaded
    assert not needs_review("reply_operator_dm", loaded, mutation=True)
    other = Permissioned("another source", "restricted", frozenset())
    assert needs_review("write_operator_notebook", [*loaded, other], mutation=True) == [
        other
    ]


async def test_edits_and_storage_failure(tools, monkeypatch, tmp_path):
    write = tools.tools["write_operator_notebook"].function
    assert "exceeds" in await write(dm(), "index", "a" * 2501, 0)
    results = await asyncio.gather(
        *(write(dm(), "index", body, 0) for body in ("a", "b"))
    )
    assert sum("conflict" in result for result in results) == 1
    ctx = dm()
    await operator_notebook.orientation(ctx.deps)
    assert '"revision": 2' in await write(ctx, "index", "edited", 1)
    monkeypatch.setattr(settings, "operator_notebook_path", str(tmp_path))
    assert "unavailable" in await operator_notebook.orientation(dm().deps)
    assert "unavailable" in await write(dm(), "index", "secret", 0)
    assert not (await notebook.find_pages("secret"))["pages"]
