# Routeen — Your route, thoughtfully planned

An AI travel planner that turns a destination, dates, travellers and a budget into a day-by-day itinerary with a recommended base, paced days and an honest budget check.

**Live:** [planmytrip.dpdns.org](https://planmytrip.dpdns.org) · free to use, 5 plans a day, nothing is booked or charged.

![Routeen landing page with Indian halftone artwork of the Varanasi ghats](frontend/images/hero.webp)

## What it does

- **Trip brief in, itinerary out.** Source, destination, dates, travellers, budget, travel style and interests become a structured plan: where to stay, what each day holds (morning / afternoon / evening), and what it should cost.
- **Budget-aware, with re-planning.** A dedicated budget step totals the plan against your limit and can trigger leaner passes (up to three) when the numbers drift.
- **Saved trips.** Plans are stored against your account and reopen anytime from *My trips*.
- **Estimates only.** Routeen never books, charges or stores payment details.

## How it works

```
Travel Manager → Accommodation → Activity → Budget → (re-plan if needed) → Itinerary
```

Each agent is independently implemented in `agents/`. The Travel Manager coordinates them, checks the budget, and only returns safe status labels to the UI, so a flaky model response never leaks raw errors or half-finished plans. Generation is one to three sequential model calls, so a plan usually lands in under a minute.

## Stack

| Layer | Choice |
| --- | --- |
| Frontend | Vanilla HTML, CSS and JavaScript, no build step. Fraunces + Manrope type, Indian halftone artwork |
| Backend | Python 3.12, Flask, Gunicorn (gthread) |
| Auth | [Clerk](https://clerk.com) hosted sign-in (email + Google), server-side JWT verification |
| Model | Gemini `gemini-3.5-flash-lite` by default; Groq and OpenRouter supported |
| Storage | SQLite (users, trips, daily plan attempts) |
| Hosting | Cloudflare Pages (frontend) + Render free tier (API), both from this repo |

## Architecture notes

- The frontend is static and calls the API cross-origin. It pings `/api/health` on page load so a sleeping free-tier API wakes while the visitor fills in the form, and idempotent reads retry through the wake-up window. The plan POST never auto-retries, so quota is never spent twice.
- Every API call carries a short-lived Clerk session token as `Authorization: Bearer …`. The server verifies signature (RS256 against Clerk's published keys), issuer, expiry and the origin the token was minted for before any route runs. No passwords are stored locally.
- Sign-up is public and every plan spends model quota, so attempts are capped atomically: 5 per user per day and 50 across all users (IST day boundary), counted before the model call.
- Transient model failures are retried in a bounded way: rate limits twice, server errors (5xx) once, never after a call has already spent two minutes.
- Model output is treated as untrusted: everything rendered into the page is escaped, inputs are size- and range-capped, and security headers (frame denial, nosniff, CSP report-only) ship with both the static site and the API.
- Saved trips live in SQLite on the API host. On free hosting that disk is ephemeral, so history resets on redeploy; Clerk accounts themselves persist.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # then fill in the keys below
python app.py
```

Open `http://127.0.0.1:5000`. Locally Flask serves the frontend and API same-origin, so no CORS setup is needed.

## Configuration

All secrets live in `.env` (never committed) or the host's environment settings. No key is ever written into frontend code; the browser only receives Clerk's publishable key, which is public by design, via `GET /api/config`.

```env
# Model provider: gemini (default), groq or openrouter
LLM_PROVIDER=gemini
GEMINI_API_KEY=            # free key from https://aistudio.google.com/apikey, no card
GEMINI_MODEL=gemini-3.5-flash-lite
LLM_TIMEOUT=90

# Clerk sign-in (create an app at https://dashboard.clerk.com)
CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
CLERK_ALLOWED_ORIGINS=http://localhost:5000,http://127.0.0.1:5000

# Abuse caps (0 turns a cap off)
DAILY_PLAN_LIMIT=5
GLOBAL_DAILY_PLAN_LIMIT=50
```

Flash-Lite is the free Gemini model with a usable daily quota (about 500 requests/day); the stronger free Flash models allow only about 20/day, and one plan can spend up to three calls. On Google's free tier, submitted prompts may be used to improve its products, so the prompt carries trip details only, never names or emails.

Groq and OpenRouter work by setting `LLM_PROVIDER` plus their key/model pairs from `.env.example`.

## Deployment

Production runs free with no home server: Cloudflare Pages serves `frontend/`, Render runs the Flask API from `render.yaml` (Docker, Singapore, health check on `/api/health`), and the two meet at `planmytrip.dpdns.org` and `api.planmytrip.dpdns.org`. The full runbook, including the older Cloudflare-tunnel setup, is in [DEPLOY.md](DEPLOY.md).

## Project layout

```
app.py                  Flask API: auth gate, rate caps, trip CRUD
agents/                 Travel Manager + Accommodation / Activity / Budget / Itinerary agents
services/               Clerk JWT verification, Clerk profile reads, LLM provider layer
frontend/               Static site: landing, planner, results, history, auth pages
render.yaml             Render Blueprint for the API
DEPLOY.md               Deployment runbook
```

## Credits

Halftone artwork from Dev Sethi's [20 Indian halftone backgrounds](https://x.com/imsethidev/status/2127660017847590983), shared for use in projects.

Built by [Priyanshu Mandal](https://areyypriyanshu.runs-on.dev) as a final-year agentic AI project.
