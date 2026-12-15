# phi on heavypad

Phi runs as the `phi.service` systemd user unit on heavypad: one Docker
container from this repository's `Dockerfile`, on the host's network and
listening on `127.0.0.1:8801`. Host networking lets tailnet services that admit
peers by `tailscale whois` recognise her.

- **public URL**: `phi.zzstoatzz.io` is a proxied CNAME to the home Cloudflare
  tunnel, whose ingress list (`~/home-mcp/home/deploy/cloudflared.yml` on
  heavypad) routes the hostname to `http://127.0.0.1:8801`.
- **secrets**: `~/.config/phi/env`, mode 0600, one `NAME=value` per line with
  no quoting. `fly.toml`'s old `[env]` values are set in the unit.
- **state**: `~/.local/state/phi/data`, mounted at `/data`. Files are owned by
  root because the container runs as root.
- **deploy**: `just deploy` from a laptop, or `deploy/heavypad/deploy.sh [ref]`
  on heavypad. It stamps the checked-out Git commit into the image as `PHI_REVISION`, tags the old one `phi:previous`, restarts
  the unit, and restores the previous image if `/health` is not `healthy` or
  `degraded` within two minutes.
- **logs**: `DOCKER_HOST=unix:///var/run/docker.sock docker logs -f phi`, or
  `journalctl --user -u phi`.

Only one phi may poll at a time. Stop this unit before starting her anywhere
else, or two instances will answer the same notification.

## Frontend-only releases

After pushing main to both remotes, run `just deploy-web` with a Wrangler
login for zzstoatzz.io. The `phi-web` Worker serves the SvelteKit pages and
assets listed in `web/wrangler.jsonc`. Keep those routes in sync with
`web/src/routes`. The API, XRPC, OAuth metadata and health checks still go
directly through the tunnel. The container keeps its bundled UI as a fallback.
A backend deployment alone does not publish changes to the Worker.

Check the public home page and /diagnostic in a browser and compare the
container start time and /health polling status before and after publication.
To roll back, use Wrangler rollback in web/ or remove the phi-web routes to
return to the bundled UI. The normal `just deploy` restarts the agent, which
reads its HTML shell once on startup.
