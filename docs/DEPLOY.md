# Deploying Vera so it stays up for days

What the judge needs: a public HTTPS URL that never sleeps (3 failed health checks = disqualified),
answers in < 30 s, and keeps its in-memory state (so exactly one long-running process).

## Option A (recommended): small VPS + Docker + Caddy
Any 1 vCPU / 1 GB VPS works (DigitalOcean Bangalore, AWS Lightsail Mumbai, Hetzner, …).

```bash
# on the server (Ubuntu)
curl -fsSL https://get.docker.com | sh
git clone <your repo> vera-bot && cd vera-bot     # or scp the folder
cp .env.example .env && nano .env                # ANTHROPIC_API_KEY, TEAM_*, DOMAIN
docker compose up -d --build
docker compose logs -f bot                        # watch it start
curl https://$DOMAIN/v1/healthz
```
- **DOMAIN:** point an A record at the server IP. No domain? Use `<ip-with-dashes>.sslip.io`
  (e.g. `203-0-113-7.sslip.io`) — it resolves to your IP and Caddy gets a real certificate for it.
- **Restarts:** `restart: unless-stopped` brings the bot back after crashes and reboots; the SQLite
  mirror in `./data` restores contexts, conversations and suppression state on startup.
- **Firewall:** open 80 and 443 only (`ufw allow 80,443/tcp`); the bot port is bound to localhost.
- **Updating:** `git pull && docker compose up -d --build` (state survives via `./data`).

## Option B: Railway / Render (no server to manage)
Deploy the repo with its Dockerfile. Requirements:
- A **paid, always-on** instance (free tiers sleep → failed health checks).
- A **persistent volume** mounted at `/srv/data` (keeps `vera.db` across redeploys).
- Environment variables from `.env.example` (at least `ANTHROPIC_API_KEY`, `TEAM_NAME`).
- Health check path: `/v1/healthz`. The container honours `$PORT`.
- Instances/replicas: exactly **1**.

### Render demo
`render.yaml` deploys the bot and its demo page (`/`) on Render's free plan. The only secret it asks
for is `GROQ_API_KEY`. The free plan sleeps when idle and loses state on restart, which is fine for
the demo but not for judging. Demo visitors each get their own in-memory bot, separate from `/v1/*`.

## Avoid
- Free tiers that sleep when idle; ngrok (URL changes / laptop sleeps); serverless platforms
  (Vercel, Lambda, Cloud Run with scale-to-zero) — they're stateless and would lose contexts.
- Multiple uvicorn workers or replicas — each would have different state.

## Keep an eye on it
- Free uptime monitor (e.g. UptimeRobot) on `https://<domain>/v1/healthz` every 5 min with alerts.
- Set a monthly spend limit on the API key in the Claude Console.
- Before submitting: `make load BOT_URL=https://<domain>` then
  `make judge BOT_URL=https://<domain>` against the *public* URL, then leave it running for a day
  and check `docker compose logs bot` for errors.
- Don't re-run `make load` against the live URL after submitting — the judge owns the state then.
  (The judge may call `POST /v1/teardown` at the end; that wipes state by design.)
