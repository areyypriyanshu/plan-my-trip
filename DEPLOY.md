# Deploying Wayfinder

The app runs as two containers on the instabox sandbox: `wayfinder` (gunicorn
serving Flask and the frontend) and `tunnel` (cloudflared, which gives it
`https://planmytrip.dpdns.org`). The SQLite database lives on the
`wayfinder-data` volume, so a rebuild keeps every saved trip.

## 1. Clerk (one time, in the dashboard)

1. At <https://dashboard.clerk.com> create an application, choosing **Shared
   domains** so Clerk gives you a host of the form `your-app.clerk.accounts.dev`.
2. **User & authentication** → leave email + password on. Add **Google** under
   SSO connections → *For all users*. A development instance uses Clerk's own
   shared Google credentials, so there is no Google Cloud project to make.
3. Turn **phone number required for sign-up** off: Clerk does not support
   Indian (+91) numbers, so with it on nobody here can register.
4. Copy both keys from **API keys** into `.env`:
   `CLERK_PUBLISHABLE_KEY` (public, it reaches the browser) and
   `CLERK_SECRET_KEY` (server only, never committed).

`CLERK_ALLOWED_ORIGINS` must list every origin people sign in on, comma
separated — `https://planmytrip.dpdns.org,http://localhost:5000`. It is checked
against the `azp` claim, so a token minted for another site is refused.

## 2. The Cloudflare tunnel

The tunnel from the home server can be reused; a tunnel is just a token, and
whoever runs it receives the traffic.

1. Cloudflare dashboard → **Zero Trust** → **Networks** → **Tunnels** → open the
   tunnel for `planmytrip.dpdns.org`.
2. Add (or edit) a **public hostname**: `planmytrip.dpdns.org` with service
   `http://wayfinder:5000`. The hostname is a container name on the compose
   network, so the tunnel reaches the app without a published port.
3. Copy the tunnel token from its **Configure** page into `.env` as
   `CLOUDFLARE_TUNNEL_TOKEN`. If the old tunnel is gone, create a new one; the
   `dpdns.org` nameservers stay on Cloudflare, so the DNS record is automatic.

## 3. The sandbox

On the machine that has the instabox CLI signed in (`instabox login`):

```bash
instabox push <sandbox> ~/Downloads/plan-my-trip plan-my-trip --all
instabox exec <sandbox> -- bash -lc 'cd ~/plan-my-trip && docker compose up -d --build'
```

`--all` includes the gitignored `.env`, which is how the keys get there without
being committed. If you would rather not push it, create the file on the box
with `instabox exec <sandbox> -- bash -lc 'nano ~/plan-my-trip/.env'`.

Check it started, and watch the logs while the first request runs:

```bash
instabox exec <sandbox> -- bash -lc 'cd ~/plan-my-trip && docker compose ps'
instabox exec <sandbox> -- bash -lc 'cd ~/plan-my-trip && docker compose logs -f --tail 50'
```

The app is also published straight on the sandbox at port 5001:

```bash
instabox port publish <sandbox> 5001 --name wayfinder
```

That prints an `https://5001-<sandbox-id>.instabox.tech` URL — useful to tell
whether a problem is the app or the tunnel.

## 4. Updating

```bash
git pull
instabox push <sandbox> ~/Downloads/plan-my-trip plan-my-trip --all
instabox exec <sandbox> -- bash -lc 'cd ~/plan-my-trip && docker compose up -d --build'
```

Rebuilding keeps the people and trips already stored, because the database is
a named volume rather than part of the image.

## Notes

- The instabox free plan pauses an idle sandbox after 30 minutes; the launchd
  keepalive that already keeps Smart Print awake works for this sandbox too.
- Coolify on the same box is untouched: this stack is plain `docker compose`,
  on its own port and volume, so a Smart Print redeploy cannot disturb it.
- Clerk's development instance is what a demo needs. A production instance
  requires its own domain for Clerk (for example `clerk.planmytrip.dpdns.org`)
  and its own Google OAuth credentials, and Clerk does not move users between
  the two.
