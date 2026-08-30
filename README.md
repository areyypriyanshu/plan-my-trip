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

## AI API setup

The app supports Groq and OpenRouter. Create a private `.env` file from the tracked example, then add your API key. Never place a key in frontend JavaScript or commit the `.env` file.

```powershell
Copy-Item .env.example .env
```

On macOS or Linux, use `cp .env.example .env` instead.

If a Groq request returns HTTP 403 / error 1010, use OpenRouter instead or resolve the access restriction in the Groq account; that response is an account/network access block, not an application-code error.

```env
# Groq (recommended)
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
