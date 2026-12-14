"""Cloud LLM integration for Gemini, Groq and OpenRouter.

All three speak the OpenAI chat-completions format, Gemini through Google's
compatibility endpoint, so one request builder serves every provider.
"""
import json
import os
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi


class LLMServiceError(Exception):
    """Safe error returned when the configured AI provider fails."""


def _provider_settings():
    provider = os.getenv("LLM_PROVIDER", "groq").lower().strip()
    timeout = int(os.getenv("LLM_TIMEOUT", "90"))
    if provider == "gemini":
        return {
            "provider": provider,
            "name": "Gemini",
            "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            "key": os.getenv("GEMINI_API_KEY"),
            "key_env": "GEMINI_API_KEY",
            # Flash-Lite is the free-tier model with a usable daily quota
            # (about 500 requests/day); the stronger free Flash models allow
            # only about 20/day, which a public demo exhausts immediately.
            "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            "timeout": timeout,
            "headers": {},
            # Temperature is deprecated and ignored on current Gemini
            # models, and thinking tokens share the output budget, so the
            # default ceiling is higher than for the other providers.
            "temperature": None,
            "max_tokens": 8192,
            "structured": True,
        }
    if provider == "groq":
        return {
            "provider": provider,
            "name": "Groq",
            "url": "https://api.groq.com/openai/v1/chat/completions",
            "key": os.getenv("GROQ_API_KEY"),
            "key_env": "GROQ_API_KEY",
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            "timeout": timeout,
            "headers": {},
            "temperature": 0.2,
            "max_tokens": 4096,
            "structured": False,
        }
    if provider == "openrouter":
        return {
            "provider": provider,
            "name": "OpenRouter",
            "url": "https://openrouter.ai/api/v1/chat/completions",
            "key": os.getenv("OPENROUTER_API_KEY"),
            "key_env": "OPENROUTER_API_KEY",
            "model": os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            "timeout": timeout,
            "headers": {
                "HTTP-Referer": os.getenv("APP_URL", "http://localhost:5000"),
                "X-OpenRouter-Title": "Wayfinder AI Travel Planner",
            },
            "temperature": 0.2,
            "max_tokens": 4096,
            "structured": False,
        }
    raise LLMServiceError("LLM_PROVIDER must be 'gemini', 'groq' or 'openrouter'.")


def generate_json(prompt, schema=None):
    """Ask the configured provider for a JSON-only response."""
    settings = _provider_settings()
    if not settings["key"]:
        raise LLMServiceError(f"{settings['key_env']} is missing from the .env file.")

    # Gemini accepts the plan schema itself, which pins the response shape
    # instead of relying on the prompt alone. The other providers keep plain
    # JSON mode; travel_manager validates the shape either way.
    if schema and settings["structured"]:
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": "trip_plan", "schema": schema},
        }
    else:
        response_format = {"type": "json_object"}

    payload = {
        "model": settings["model"],
        "messages": [
            {
                "role": "system",
                "content": "You are a precise travel-planning assistant. Return valid JSON only, with no Markdown or extra text.",
            },
            {"role": "user", "content": prompt},
        ],
        # Longer trips need enough room for every daily activity object.
        # This can be overridden on the server without changing code.
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", settings["max_tokens"])),
        "response_format": response_format,
    }
    if settings["temperature"] is not None:
        payload["temperature"] = settings["temperature"]

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings['key']}",
        "User-Agent": "Wayfinder/1.0 (+https://planmytrip.dpdns.org)",
        **settings["headers"],
    }
    # Free tiers rate-limit by the minute (429) and the model itself
    # sometimes answers 503 UNAVAILABLE under load. Both are worth waiting
    # out briefly instead of failing the plan: two retries for a rate
    # limit, one for a server error, and none once this call has already
    # spent two minutes, so retries cannot push a plan past the server
    # timeout or multiply quota use on a bad-overload day.
    body = None
    started = time.monotonic()
    retries = {429: [5, 15], 500: [10], 502: [10], 503: [10], 504: [10]}
    while True:
        try:
            request = Request(
                settings["url"],
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            # certifi avoids macOS/Python certificate-store issues when
            # calling a cloud API, while retaining HTTPS verification.
            ssl_context = ssl.create_default_context(cafile=certifi.where())
            with urlopen(request, timeout=settings["timeout"], context=ssl_context) as response:
                body = json.loads(response.read().decode("utf-8"))
            break
        except HTTPError as exc:
            waits = retries.get(exc.code) or []
            if waits and time.monotonic() - started < 120:
                time.sleep(waits.pop(0))
                continue
            detail = ""
            try:
                error = json.loads(exc.read().decode("utf-8")).get("error") or {}
                if isinstance(error, dict) and error.get("message"):
                    detail = f" {str(error['message'])[:200]}"
                elif isinstance(error, str):
                    detail = f" {error[:200]}"
            except (OSError, ValueError, AttributeError):
                pass
            raise LLMServiceError(
                f"{settings['name']} returned HTTP {exc.code}.{detail} "
                "Check the API key, selected model, and account quota."
            ) from exc
        except URLError as exc:
            raise LLMServiceError(
                f"Could not reach {settings['name']}. Check your internet connection and try again."
            ) from exc
        except TimeoutError as exc:
            raise LLMServiceError(f"{settings['name']} took too long to generate the itinerary. Please try again.") from exc
    try:
        content = body["choices"][0]["message"]["content"]
        return json.loads(content), []
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise LLMServiceError(f"{settings['name']} returned an invalid itinerary. Please try again.") from exc
