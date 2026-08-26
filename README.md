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

Create a `.env` file in the project root and add `GEMINI_API_KEY=your_key_from_google_ai_studio` and `GEMINI_MODEL=gemini-3.6-flash`. Every specialist agent uses Gemini's Interactions API with Google Search grounding: accommodation, activities, budget, and itinerary synthesis. The API key never reaches the browser. There is no local-planning fallback; if Gemini is unavailable, the user receives a plain-language error.

## Agentic pipeline

`Travel Manager → Accommodation → Activity → Budget → (re-plan if needed) → Itinerary`

Each agent is independently implemented in `agents/`. The coordinator runs at most three planning attempts and returns only safe status labels to the UI.
