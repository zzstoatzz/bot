# runtime health

`/health` returns 503 when the poller is stopped without being paused or when
no poll iteration has completed in `health_stale_after` seconds (default 30x
`notification_poll_interval`). nothing outside the process acts on that status:
systemd restarts `phi.service` only when the container exits (`Restart=always`,
so an upstream outage cannot exhaust a finite restart budget). so
`core/watchdog.py` applies the same decision every 15s and exits the process
non-zero. startup (auth, schedule seeding; bio refresh runs in the background)
finishes well inside the two minutes `deploy/heavypad/deploy.sh` waits before
it restores the previous image.

`/health` reports `degraded` (still 200) when a model's provider refuses its
account: out of credits or quota, or a key it rejects. Every model phi builds
goes through `core/model_health.py`, which marks the model unavailable on
such a refusal and clears it on that model's next answered request. The poll
loop keeps ticking through an outage like that, so liveness alone reads
healthy while every run fails; a restart cannot fix it and a 503 would take
the site off routing, so the watchdog ignores it. `reason` and
`models_unavailable` name the model, the site's status pill reads
"model unavailable", and the Prefect `phi-trigger` validation, which requires
`healthy`, refuses to start a pass. The state is per process: a restart
reads healthy until the next refused request.

## private recovery watch

Set `RECOVERY_MCP_URL` to the alerts service's `/phi/mcp` and
`RECOVERY_MCP_TOKEN` to Phi's dedicated bearer to enable the background
watch. Poll failures retain the cursor in the operator report database.
Phi respects pause and operator override, probes Pollz again, and wakes with
the event if Pollz is still down. The cursor advances once her run finishes.

## Private noti watch

Set NOTI_MCP_URL to https://noti-mcp-zig.fastmcp.app/mcp and NOTI_MCP_TOKEN
to a dedicated read-only workspace token. Remove both to disable. The first poll
starts at head. Inspect started, last_poll and cursor in noti_watch and aggregate
mode/action counts in noti_decisions in the private operator reports database.
Reasons expire after 30 days of activity. Keep them out of public surfaces.
After reviewing a day of decisions, set NOTI_DM_ENABLED=true and restart.
Events logged before the first 24 hours or over an hour old stay silent.
Pause, voice reset and operator override suspend processing. The classifier
has no tools. An actionable notification wakes Phi; only her own report can
reach the operator.

## Typeahead watch

Phi records https://typeahead.waow.tech/health/search every minute in the private
operator reports database: counts in `typeahead_samples`, episodes in
`typeahead_episodes`, and each change of the machine or engine answering searches in
`typeahead_servers`. Typeahead's label opens and closes an episode, and five
minutes without a usable answer counts as one. A changed label, at least twice the
failures she last saw, or half the share of working searches wakes Phi once,
and `look_again` lets her pick a later time herself. A run that fails is retried every five minutes while the change stands. Pause,
voice reset and operator override hold the wake back; recording continues.

The watch sends nothing itself. When her model is down no DM goes out, and none
goes out when heavypad is down: typeahead raises its own alerts for both. Set
TYPEAHEAD_WATCH_ENABLED=false and restart to turn it off.
