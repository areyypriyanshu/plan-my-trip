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

## 5. Free hosting: Cloudflare Pages + Render (current plan)

The home server is off, so the tunnel setup above no longer serves anything.
The replacement splits the app: the static `frontend/` on Cloudflare Pages
(never sleeps, loads instantly) and the Flask API as a free Render web
service. The browser calls the API directly, not through Cloudflare, because
a generation can take up to ~270 seconds and Cloudflare's proxy would cut a
proxied request off long before that. `frontend/js/api-config.js` holds the
API address for the public domain and Pages previews, and stays empty
(same-origin) for local and Docker use.

Deploy in this order, API first:

0. **Merge first**: this setup lives on the `deploy/pages-render` branch.
   Merge it to `main` and push before connecting anything, because both
   platforms default to `main` and would otherwise deploy the old code.
1. **Render**: dashboard → New → Blueprint → connect this repo, branch
   `main`. `render.yaml` creates the free Docker service in Singapore with
   health check `/api/health`. Enter the three secrets it asks for
   (`GEMINI_API_KEY`, `CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`). The
   Gemini key is free from <https://aistudio.google.com/apikey> with no
   card; after creating it, check the project's rate-limit page in AI
   Studio and confirm `gemini-3.5-flash-lite` shows roughly 500
   requests/day, since Google does not guarantee published figures. Note
   the free tier's terms: Google may use submitted prompts to improve its
   products, so only trip details (never names or emails) go in the
   prompt. To fall back to the previous OpenRouter setup instead, change
   `LLM_PROVIDER` to `openrouter` and add `OPENROUTER_API_KEY` in the
   service's environment. Wait for the deploy, then open
   `https://<service>.onrender.com/api/health` and check it returns
   `{"status":"ok"}` (first hit after idle takes about a minute).
2. **API domain**: Render service → Settings → Custom Domains → add
   `api.planmytrip.dpdns.org`. In Cloudflare DNS for the domain, add the
   CNAME Render shows, set to **DNS only** (grey cloud). If that subdomain
   cannot be created, put the `onrender.com` address in
   `frontend/js/api-config.js` instead and push.
3. **Pages**: Cloudflare dashboard → Workers & Pages → Create → Pages →
   connect this repo, production branch `main`, root directory left as the
   repo root. Build command `exit 0` (there is no build; the dashboard may
   reject a blank field); build output directory `frontend`.
   Then Custom domains → add `planmytrip.dpdns.org`, deleting the old tunnel
   DNS record for that name when Cloudflare asks about the conflict.
4. **Check**: open the site, sign in, plan one trip end to end, and confirm
   it appears under My trips. `CLERK_ALLOWED_ORIGINS` and
   `CORS_ALLOWED_ORIGINS` in `render.yaml` already list the public origin;
   to test on the temporary `*.pages.dev` address first, add that exact
   origin to both variables in Render and remove it afterwards. The
   permanent `*.pages.dev` address will not sign in unless its origin is
   added the same way; the custom domain is the public address.

Known free-tier behaviour, accepted for now:

- Render sleeps after ~15 idle minutes. Every page pings `/api/health` on
  load, so the wake-up overlaps with reading and filling the form.
- Render's disk is ephemeral: saved trips and the daily-limit counters reset
  whenever the service restarts or redeploys. Clerk accounts are unaffected.
  Moving trips to a hosted database is the fix when history must persist.
- `DAILY_PLAN_LIMIT` (default 5) caps plans per user per day so public
  sign-up cannot drain the model quota.
