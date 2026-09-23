"""Cloud LLM integration for Groq and OpenRouter."""
import json
import os
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi


class LLMServiceError(Exception):
    """Safe error returned when the configured AI provider fails."""


def _provider_settings():
    provider = os.getenv("LLM_PROVIDER", "groq").lower().strip()
    if provider == "groq":
        return {
            "provider": provider,
            "name": "Groq",
            "url": "https://api.groq.com/openai/v1/chat/completions",
            "key": os.getenv("GROQ_API_KEY"),
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            "timeout": int(os.getenv("LLM_TIMEOUT", "90")),
            "headers": {},
        }
    if provider == "openrouter":
        return {
            "provider": provider,
            "name": "OpenRouter",
            "url": "https://openrouter.ai/api/v1/chat/completions",
            "key": os.getenv("OPENROUTER_API_KEY"),
            "model": os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            "timeout": int(os.getenv("LLM_TIMEOUT", "90")),
            "headers": {
                "HTTP-Referer": os.getenv("APP_URL", "http://localhost:5000"),
                "X-OpenRouter-Title": "Wayfinder AI Travel Planner",
            },
        }
    raise LLMServiceError("LLM_PROVIDER must be either 'groq' or 'openrouter'.")


def generate_json(prompt, schema=None):
    """Ask the configured provider for a JSON-only response."""
    settings = _provider_settings()
    if not settings["key"]:
        variable = "GROQ_API_KEY" if settings["name"] == "Groq" else "OPENROUTER_API_KEY"
        raise LLMServiceError(f"{variable} is missing from the .env file.")

    payload = {
        "model": settings["model"],
        "messages": [
            {
                "role": "system",
                "content": "You are a precise travel-planning assistant. Return valid JSON only, with no Markdown or extra text.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        # Longer trips need enough room for every daily activity object.
        # This can be overridden on the server without changing code.
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "4096")),
        "response_format": {"type": "json_object"},
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings['key']}",
        **settings["headers"],
    }
    try:
        request = Request(
            settings["url"],
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        # certifi avoids macOS/Python certificate-store issues when calling a
        # cloud API, while retaining normal HTTPS certificate verification.
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        with urlopen(request, timeout=settings["timeout"], context=ssl_context) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        return json.loads(content), []
    except HTTPError as exc:
        raise LLMServiceError(
            f"{settings['name']} returned HTTP {exc.code}. Check the API key, selected model, and account quota."
        ) from exc
    except URLError as exc:
        raise LLMServiceError(
            f"Could not reach {settings['name']}. Check your internet connection and try again."
        ) from exc
    except TimeoutError as exc:
        raise LLMServiceError(f"{settings['name']} took too long to generate the itinerary. Please try again.") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise LLMServiceError(f"{settings['name']} returned an invalid itinerary. Please try again.") from exc
