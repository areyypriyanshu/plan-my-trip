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

## Local Ollama setup

Install [Ollama](https://ollama.com), then download the recommended local model:

```powershell
ollama pull llama3.2:3b
```

Ollama runs locally at `http://localhost:11434` and needs no API key. Optionally create a `.env` file in the project root:

```env
OLLAMA_MODEL=llama3.2:3b
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_TIMEOUT=600
```

The Travel Manager uses one local Ollama request with JSON Schema enforcement and returns distinct Accommodation, Activity, Budget, and Itinerary outputs. Local models do not have built-in live web search, so all prices and recommendations remain estimates.

## Agentic pipeline

`Travel Manager → Accommodation → Activity → Budget → (re-plan if needed) → Itinerary`

Each agent is independently implemented in `agents/`. The coordinator runs at most three planning attempts and returns only safe status labels to the UI.
