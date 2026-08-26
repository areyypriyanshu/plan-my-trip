# Wayfinder — AI Travel Planner

A final-year Agentic AI project built with Flask and vanilla HTML, CSS and JavaScript.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. The app uses SQLite for an easy local demo; `database/schema.sql` is included for the PRD's MySQL/XAMPP setup.

## Gemini + current web research

Create a `.env` file in the project root and add `GEMINI_API_KEY=your_key_from_google_ai_studio` and `GEMINI_MODEL=gemini-3.6-flash`. The Travel Manager uses one Gemini Interactions API request with Google Search grounding, then returns distinct Accommodation, Activity, Budget, and Itinerary outputs. This protects limited API quotas while keeping each responsibility visible. The API key never reaches the browser.

## Agentic pipeline

`Travel Manager → Accommodation → Activity → Budget → (re-plan if needed) → Itinerary`

Each agent is independently implemented in `agents/`. The coordinator runs at most three planning attempts and returns only safe status labels to the UI.
