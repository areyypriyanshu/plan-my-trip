"""Local Ollama integration — no cloud API key or provider quota required."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaServiceError(Exception):
    """Safe, user-facing local-model error."""


def generate_json(prompt, schema=None):
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    payload = json.dumps({
        "model": model,
        "prompt": prompt + "\nReturn valid JSON only, with no Markdown.",
        "format": schema or "json",
        "stream": False,
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    try:
        request = Request(f"{base_url}/api/generate", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        timeout = int(os.getenv("OLLAMA_TIMEOUT", "600"))
        with urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        if body.get("error"):
            raise OllamaServiceError(body["error"])
        return json.loads(body["response"]), []
    except HTTPError as exc:
        raise OllamaServiceError(f"Ollama returned HTTP {exc.code}. Make sure the selected model is installed.") from exc
    except URLError as exc:
        raise OllamaServiceError("Ollama is not running. Start Ollama, then run the selected model once.") from exc
    except TimeoutError as exc:
        raise OllamaServiceError("Ollama took too long to generate this detailed itinerary. Try again, or use a smaller local model.") from exc
    except (KeyError, json.JSONDecodeError) as exc:
        raise OllamaServiceError("Ollama returned an invalid itinerary. Please try again.") from exc
