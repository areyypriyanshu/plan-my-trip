"""Gemini + Google Search grounding, kept entirely on the server side."""
import os

def research_destination(request):
    """Return a short, current destination brief plus links Gemini grounded on.

    The function intentionally fails closed: normal local planning remains usable if
    no API key is supplied, the SDK is absent, or the upstream service is unavailable.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return {"enabled": False, "summary": None, "sources": []}
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        prompt = (
            "Create a compact, factual travel research brief for this trip: "
            f"{request['source']} to {request['destination']}, {request['days']} days, "
            f"interests: {', '.join(request['interests'])}. "
            "Use current public web information where useful. Include practical, "
            "place-specific suggestions and caveats, but do not claim hotel availability "
            "or exact booking prices. Keep it below 140 words."
        )
        interaction = client.interactions.create(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            input=prompt,
            tools=[{"type": "google_search"}],
        )
        sources, seen = [], set()
        for step in getattr(interaction, "steps", []) or []:
            for block in getattr(step, "content", []) or []:
                for annotation in getattr(block, "annotations", []) or []:
                    url = getattr(annotation, "url", None)
                    if url and url not in seen:
                        sources.append({"title": getattr(annotation, "title", None) or "Travel source", "url": url})
                        seen.add(url)
        return {"enabled": True, "summary": getattr(interaction, "output_text", "").strip(), "sources": sources[:6]}
    except Exception:
        # Do not reveal keys, provider errors, or stack traces to the browser.
        return {"enabled": False, "summary": None, "sources": []}
