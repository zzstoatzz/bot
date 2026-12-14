# Platform MCP

[Cellar tenant](https://tangled.org/zzstoatzz.io/cellar/blob/main/tenants/platform.json) · [How the handoff works](https://tangled.org/zzstoatzz.io/cellar/blob/main/docs/platform.md)

Build the stamped module with `zig build` here. Cellar builds this directory at the commit pinned in its manifest. The build adapts two pointer-width assumptions in a temporary copy of the pinned MCP SDK for wasm32. The cell has no network grants, provider credentials, or subscriptions to public streams.

## Delivery

The outbound adapter in [relay.py](relay.py) polls a private Alerts MCP with a five-minute overlap and checks active monitoring rules every five minutes. The monitors provide snapshots. A signal that clears between observations can be missed. A matching rule opens once until observed clear. The two providers use independent identities. An incomplete source page fails closed and requires investigation.

The adapter commits its source checkpoint and sanitized outbox in one local SQLite transaction. It retries without changing the event ID until the authenticated writer returns that ID. Run the user unit [platform-relay.service](platform-relay.service) with its own service directory, the adapter, and a mode 0600 relay.env containing PLATFORM_MCP_URL, PLATFORM_WRITER_TOKEN, ALERTS_READ, ALERTS_BIND_ADDRESS and ALERTS_PORT. Check the source, inventory and outbox timestamps in the state table and the queue depth. Never copy this file to Cellar.

Use separate high-entropy bearer credentials for publishing, subscription and test issuance. Only SHA-256 verifiers of the complete Authorization header go in tenant configuration. Rotate by replacing the verifier in Cellar and updating the matching client credential. A subscriber can poll and check issuance, never issue tests. The test writer calls test_alert with a unique 32-character lowercase hexadecimal request_id. A retry returns the same ID. Different IDs are rate limited to one per five minutes.

Phi reads PLATFORM_MCP_ENABLED, PLATFORM_MCP_URL and PLATFORM_MCP_TOKEN. Keep the hostname override unset for HTTPS. The subscription stores the cursor and a unique reservation in the same transaction before a bounded, tool-free review on the local model. Inspect reserved, failed, stale and undecided rows in platform_alerts locally. No automatic retry after an ambiguous review. No provider bodies, DMs, public actions or remediation. Keep the old direct alert webhook disabled. Recovery and inbox subscriptions are independent.
