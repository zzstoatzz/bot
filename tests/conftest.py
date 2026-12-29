"""Pytest configuration"""

from unittest.mock import Mock

import pytest

from bot.core.atproto_client import BotClient


@pytest.fixture
def mock_client():
    """Mock AT Protocol client"""
    client = Mock(spec=BotClient)
    client.is_authenticated = True
    return client


@pytest.fixture(autouse=True)
def lore_host(monkeypatch):
    """Every test gets its own in-memory space host behind the notebook."""
    from bot.memory import lore as lore_module
    from bot.memory import notebook
    from tests.lore_fake import FakeSpaceHost

    host = FakeSpaceHost()
    store = lore_module.Lore(session=host.session, transport=host.transport())
    monkeypatch.setattr(lore_module, "lore", store)
    monkeypatch.setattr(notebook, "lore", store)
    monkeypatch.setattr(notebook, "_lore_pages", None)
    return host
