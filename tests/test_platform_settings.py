import pytest
from pydantic import ValidationError

from bot.config import Settings


def test_platform_config(monkeypatch):
    monkeypatch.setenv("PLATFORM_MCP_ENABLED", "true")
    monkeypatch.delenv("PLATFORM_MCP_URL", raising=False)
    monkeypatch.delenv("PLATFORM_MCP_TOKEN", raising=False)
    with pytest.raises(ValidationError, match="PLATFORM_MCP_URL"):
        Settings(_env_file=None)
    monkeypatch.setenv("PLATFORM_MCP_URL", "https://first.invalid/mcp")
    with pytest.raises(ValidationError, match="PLATFORM_MCP_TOKEN"):
        Settings(_env_file=None)
    monkeypatch.setenv(
        "PLATFORM_MCP_TOKEN", "private-subscription-test-with-long-token"
    )
    for host in ["first.invalid", "second.invalid"]:
        monkeypatch.setenv("PLATFORM_MCP_URL", f"https://{host}/mcp")
        cfg = Settings(_env_file=None)
        assert str(cfg.platform_mcp_url) == f"https://{host}/mcp"
        assert "private-subscription-test-with-long-token" not in repr(
            cfg.platform_mcp_token
        )
    for url in [
        "http://host.invalid/mcp",
        "https://foo@host.invalid/mcp",
        "https://host.invalid/mcp?token=x",
        "bad",
    ]:
        monkeypatch.setenv("PLATFORM_MCP_URL", url)
        with pytest.raises(ValidationError):
            Settings(_env_file=None)
