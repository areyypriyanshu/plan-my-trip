"""Travel Manager: coordinates bounded, budget-aware cloud-model re-planning."""
import re

from services.llm_service import generate_json

PLAN_SCHEMA = {
    "type": "object",
    "required": ["accommodation", "activities", "budget", "itinerary"],
    "properties": {
        "accommodation": {"type": "object", "required": ["name", "location", "rating", "estimated_cost", "reason"], "properties": {"name": {"type": "string"}, "location": {"type": "string"}, "rating": {"type": "number"}, "estimated_cost": {"type": "number"}, "reason": {"type": "string"}}},
        "activities": {"type": "array", "items": {"type": "object", "required": ["day", "morning", "afternoon", "evening", "estimated_cost"], "properties": {"day": {"type": "integer"}, "morning": {"type": "string"}, "afternoon": {"type": "string"}, "evening": {"type": "string"}, "estimated_cost": {"type": "number"}}}},
        "budget": {"type": "object", "required": ["transport", "accommodation", "food", "activities", "misc", "recommendation"], "properties": {"transport": {"type": "number"}, "accommodation": {"type": "number"}, "food": {"type": "number"}, "activities": {"type": "number"}, "misc": {"type": "number"}, "recommendation": {"type": "string"}}},
        "itinerary": {"type": "object", "required": ["title", "note"], "properties": {"title": {"type": "string"}, "note": {"type": "string"}}}
    }
}


def _rating_as_number(value):
    """Accept common model-provided rating labels, e.g. ``"3 stars"``."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        if match:
            return float(match.group())
    raise ValueError("Accommodation Agent returned an invalid rating.")

def _normalise(data, request):
    required = {"accommodation", "activities", "budget", "itinerary"}
    # Some OpenAI-compatible models sensibly group activity entries as
    # {"days": [...]}; accept that equivalent shape as well as the original
    # Ollama list response.
    if isinstance(data.get("activities"), dict):
        activity_data = data["activities"]
        if isinstance(activity_data.get("days"), list):
            data["activities"] = activity_data["days"]
        else:
            # OpenRouter models may return a date-keyed schedule, e.g.
            # {"2026-11-10": {"morning": {"activity": "...", ...}}}.
            # Convert it to the day records consumed by the frontend.
            converted = []
            for index, entry in enumerate(activity_data.values(), start=1):
                if not isinstance(entry, dict):
                    continue
                periods = {period: entry.get(period, "") for period in ("morning", "afternoon", "evening")}
                cost = sum(
                    float(value.get("estimated_cost", 0))
                    for value in periods.values()
                    if isinstance(value, dict)
                )
                converted.append({
                    "day": index,
                    "morning": periods["morning"].get("activity", "") if isinstance(periods["morning"], dict) else str(periods["morning"]),
                    "afternoon": periods["afternoon"].get("activity", "") if isinstance(periods["afternoon"], dict) else str(periods["afternoon"]),
                    "evening": periods["evening"].get("activity", "") if isinstance(periods["evening"], dict) else str(periods["evening"]),
                    "estimated_cost": cost,
                })
            data["activities"] = converted
    if "activities" not in data and isinstance(data.get("days"), list):
        data["activities"] = data["days"]
    if not required <= data.keys() or not isinstance(data["activities"], list) or len(data["activities"]) != request["days"]:
        raise ValueError("Travel Manager returned an incomplete response.")
    stay, budget = data["accommodation"], data["budget"]
    for key in ("name", "location", "rating", "estimated_cost", "reason"):
        if key not in stay: raise ValueError("Accommodation Agent returned an incomplete response.")
    stay["rating"] = _rating_as_number(stay["rating"]); stay["estimated_cost"] = float(stay["estimated_cost"])
    for day in data["activities"]:
        for key in ("day", "morning", "afternoon", "evening", "estimated_cost"):
            if key not in day: raise ValueError("Activity Agent returned an incomplete response.")
        day["estimated_cost"] = float(day["estimated_cost"])
    for key in ("transport", "food", "misc", "recommendation"):
        if key not in budget: raise ValueError("Budget Agent returned an incomplete response.")
    budget["transport"] = float(budget["transport"]); budget["food"] = float(budget["food"]); budget["misc"] = float(budget["misc"])
    # Budget Agent independently verifies arithmetic from agent outputs.
    budget["accommodation"] = stay["estimated_cost"]
    budget["activities"] = sum(day["estimated_cost"] for day in data["activities"])
    budget["budget"] = float(request["budget"])
    budget["total_cost"] = round(sum(budget[key] for key in ("transport", "accommodation", "food", "activities", "misc")))
    budget["remaining"] = round(budget["budget"] - budget["total_cost"])
    budget["within_budget"] = budget["remaining"] >= 0
    if not budget["within_budget"]:
        budget["recommendation"] = "This estimate exceeds the stated budget. A lower-cost stay, transport option, or fewer paid activities is needed."
    return stay, data["activities"], budget, data["itinerary"]

def plan(request):
    caps = {"transport": round(request["budget"] * .20), "accommodation": round(request["budget"] * .25), "food": round(request["budget"] * .30), "activities": round(request["budget"] * .15), "misc": round(request["budget"] * .10)}
    attempts, all_sources, previous_total = [], [], None
    last_format_error = None
    for attempt in range(1, 4):
        if last_format_error:
            revision = f"Your previous response could not be displayed because {last_format_error}. Return every required field, exactly {request['days']} activity objects, and numeric INR costs."
        elif previous_total is None:
            revision = ""
        else:
            revision = f"This is budget re-plan {attempt}. The previous plan totaled ₹{previous_total}, which exceeded the limit. Replace it with a genuinely cheaper plan that obeys every cap."
        prompt = f'''You are the Travel Manager Agent coordinating Accommodation, Activity, Budget and Itinerary roles. Trip: {request['source']} to {request['destination']}, {request['start_date']} to {request['end_date']}, {request['days']} days, {request['travelers']} travelers, budget ₹{request['budget']}, style {request['travel_style']}, interests {', '.join(request['interests'])}. {revision}
The ₹{request['budget']} budget is a non-negotiable hard limit. Use economical stays, public/shared transport and mostly free activities. Maximum INR allocations: transport ₹{caps['transport']}, accommodation ₹{caps['accommodation']}, food ₹{caps['food']}, activities ₹{caps['activities']}, misc ₹{caps['misc']}. Never claim live availability or quotes.
Return exactly one JSON object with accommodation (name, location, rating, estimated_cost, reason), activities (exactly {request['days']} days with day, morning, afternoon, evening, estimated_cost), budget (transport, accommodation, food, activities, misc, recommendation), and itinerary (title, note). Include every day from 1 through {request['days']}; keep each morning, afternoon, and evening activity under 12 words. All amounts are INR estimates for the full group.'''
        data, sources = generate_json(prompt, PLAN_SCHEMA); all_sources.extend(sources)
        try:
            stay, activities, budget, itinerary = _normalise(data, request)
        except (ValueError, TypeError) as exc:
            last_format_error = str(exc)
            if attempt < 3:
                continue
            raise ValueError("The itinerary service returned an incomplete plan after three attempts. Please try again.") from exc
        attempts.append({"attempt": attempt, "within_budget": budget["within_budget"], "total": budget["total_cost"]})
        if budget["within_budget"] or attempt == 3:
            return {"overview": request, "accommodation": stay, "budget": budget, "itinerary": {**itinerary, "days": activities}, "replanning": attempts, "budget_exceeded": not budget["within_budget"], "research": {"enabled": False, "summary": None, "sources": list({s["url"]: s for s in all_sources}.values())}}
        previous_total = budget["total_cost"]
