# Wayfinder — AI Travel Planner

A final-year Agentic AI project built with Flask and vanilla HTML, CSS and JavaScript.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

If you have already installed dependencies, run `pip install -r requirements.txt` once more after this update so Python can verify secure API connections.

Open `http://127.0.0.1:5000`. The app uses SQLite for an easy local demo; `database/schema.sql` is included for the PRD's MySQL/XAMPP setup.

## Sign-in with Clerk

People sign in through [Clerk](https://clerk.com); the app no longer stores passwords or issues its own tokens. Create an application in the Clerk dashboard and put its two keys in `.env`:

```env
CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
CLERK_ALLOWED_ORIGINS=http://localhost:5000
```

The publishable key is public and reaches the browser through `GET /api/config`; the secret key stays on the server. Every API call carries a short-lived Clerk session token as `Authorization: Bearer …`, and the server verifies it against the instance's published keys — signature, issuer, expiry and the origin it was minted for — before a route runs. The first time a Clerk user appears, their name and email are read once from Clerk's Backend API and kept locally, and trips are owned by that local row.

Email + password and Google are both offered on the sign-in pages. For deployment, including the Cloudflare tunnel that serves the public domain, see [DEPLOY.md](DEPLOY.md).

## AI API setup

The app supports Gemini, Groq and OpenRouter. Create a private `.env` file from the tracked example, then add your API key. Never place a key in frontend JavaScript or commit the `.env` file.

```powershell
Copy-Item .env.example .env
```

On macOS or Linux, use `cp .env.example .env` instead.

If a Groq request returns HTTP 403 / error 1010, use OpenRouter instead or resolve the access restriction in the Groq account; that response is an account/network access block, not an application-code error.

```env
# Gemini (free key from https://aistudio.google.com/apikey, no card)
LLM_PROVIDER=gemini
GEMINI_API_KEY=paste-your-key-here
GEMINI_MODEL=gemini-3.5-flash-lite
LLM_TIMEOUT=90
```

Flash-Lite is the free Gemini model with a usable daily quota (about 500 requests/day); the stronger free Flash models allow only about 20/day. On the free tier Google may use submitted prompts to improve its products, so the prompt carries trip details only, never names or emails.

Or use Groq:

```env
LLM_PROVIDER=groq
GROQ_API_KEY=paste-your-key-here
GROQ_MODEL=openai/gpt-oss-20b
LLM_TIMEOUT=90
```

Or use OpenRouter:

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=paste-your-key-here
OPENROUTER_MODEL=openai/gpt-4o-mini
LLM_TIMEOUT=90
```

The Travel Manager uses one cloud-model request and returns distinct Accommodation, Activity, Budget, and Itinerary outputs. Prices and recommendations remain estimates unless a live research feature is added.

## Agentic pipeline

`Travel Manager → Accommodation → Activity → Budget → (re-plan if needed) → Itinerary`

Each agent is independently implemented in `agents/`. The coordinator runs at most three planning attempts and returns only safe status labels to the UI.
