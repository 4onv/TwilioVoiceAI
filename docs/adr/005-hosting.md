# ADR-005: Hosting and tunneling

- **Status:** Proposed. The demo host is chosen after spike **S4** (week 2).
- **Date:** 2026-12-14
- **Proposer:** Lane D

## Context
- **Development:** runs on laptops. Twilio must reach the laptop over HTTPS and WSS.
- **Demo + judging:** the number must answer reliably from **Jan 24 through Feb 16, 2027** ([rules](https://twilio.devpost.com/rules)): long-lived WebSockets, low latency to Twilio (US), persistent SQLite + audio files, ideally $0.

## Options
| Option | WebSockets | Always on | Persistent disk | Cost | Notes |
|---|---|---|---|---|---|
| Laptop + ngrok (free) | Yes | **No** | Yes | $0 | Dev only; the URL changes on restart |
| Free-tier PaaS (Render/Railway-style) | Usually | Often sleeps when idle → cold start on a judge's call | Often ephemeral | $0–5 | **Unverified** per provider; cold start is a serious risk |
| Google Cloud Run | Yes (with request timeouts) | Min-instances = paid | No (needs an external DB) | Low $ | Timeouts are a risk for long calls |
| Always-free VM (e.g., an Oracle Cloud free-tier VM) | Yes | Yes | Yes | $0 (**assumption**, verify eligibility) | Sign-up friction; manual ops |
| Small paid VM / VPS in a US region | Yes | Yes | Yes | ~$4–6/month | Simple and predictable |

## Decision
- **Dev:** laptop + ngrok. One shared dev number; whoever is testing runs `make twilio-point`.
- **Demo/judging:** a **single always-on Linux VM in a US East region**, running the app in Docker with Caddy for automatic HTTPS, SQLite and audio on the local disk, and a nightly backup to a second location. Spike S4 picks between an always-free VM and a ~$5/month VPS. The deciding test: 20 consecutive calls with no cold start, plus first-token latency within budget.

## Consequences
- Lane D writes `deploy/` (Dockerfile, Caddyfile, systemd unit) and a one-command deploy (`make deploy`).
- The number's **fallback URL** points to a static TwiML Bin, so an outage degrades to an in-character "mic is down" message instead of an error.
- Uptime check every 5 min (a free external monitor) to `/health`, alerting the team channel during Feb 4–16.

## Reversal cost
**Low.** The app is a stateless container plus a data folder, so moving hosts means copying the folder and re-pointing DNS (about 1 hour).

## As built (Dec 24)
`make dev` plus a tunnel runs locally. A `Dockerfile` and `compose.yaml` now run the same server with saved memory in a volume. The Caddy setup, backups, uptime check and `make deploy` are not built. No demo host has been chosen (spike S4 is scheduled for week 2). See the [deployment guide](../guides/deployment.md).
