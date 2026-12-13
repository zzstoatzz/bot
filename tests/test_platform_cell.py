"""The Zeldi host rejects guest overrides of transport-owned headers."""

import re
from pathlib import Path


def test_cell_leaves_encoding_and_host_to_zeldi():
    cell = (Path(__file__).parents[1] / "deploy/platform/cell.zig").read_text()
    headers = {name.lower() for name in re.findall(r'header\("([^"]+)"', cell)}
    assert "mcp-method" in headers
    assert headers.isdisjoint({"host", "accept-encoding"})
