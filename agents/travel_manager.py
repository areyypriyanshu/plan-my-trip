"""Travel Manager: coordinates bounded, budget-aware Ollama re-planning."""
from services.ollama_service import generate_json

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

def _normalise(data, request):
    required = {"accommodation", "activities", "budget", "itinerary"}
    if not required <= data.keys() or not isinstance(data["activities"], list) or len(data["activities"]) != request["days"]:
        raise ValueError("Travel Manager returned an incomplete response.")
    stay, budget = data["accommodation"], data["budget"]
    for key in ("name", "location", "rating", "estimated_cost", "reason"):
        if key not in stay: raise ValueError("Accommodation Agent returned an incomplete response.")
    stay["rating"] = float(stay["rating"]); stay["estimated_cost"] = float(stay["estimated_cost"])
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

def _destination_only(stay, activities, source):
    """Source-city attractions are invalid; only the destination belongs in the plan."""
    source = source.strip().lower()
    place_text = " ".join([stay["location"], *(f"{day['morning']} {day['afternoon']} {day['evening']}" for day in activities)]).lower()
    return source not in place_text

def plan(request):
    caps = {"transport": round(request["budget"] * .20), "accommodation": round(request["budget"] * .25), "food": round(request["budget"] * .30), "activities": round(request["budget"] * .15), "misc": round(request["budget"] * .10)}
    attempts, all_sources, previous_total, location_issue = [], [], None, False
    for attempt in range(1, 4):
        revision_parts = []
        if previous_total is not None: revision_parts.append(f"The previous plan totaled ₹{previous_total}, which exceeded the limit. Replace it with a genuinely cheaper plan that obeys every cap.")
        if location_issue: revision_parts.append(f"The previous plan incorrectly included attractions from the origin, {request['source']}. Replace every such stay and activity with places in {request['destination']} only.")
        revision = " ".join(revision_parts)
        prompt = f'''You are the Travel Manager Agent coordinating Accommodation, Activity, Budget and Itinerary roles. Trip origin: {request['source']}. Destination: {request['destination']}. Dates: {request['start_date']} to {request['end_date']}; {request['days']} days; {request['travelers']} travelers; budget ₹{request['budget']}; style {request['travel_style']}; interests {', '.join(request['interests'])}. {revision}
The source is for transport context only. The accommodation and every morning, afternoon, and evening activity MUST be located in {request['destination']} only. Do not include any attraction, hotel, restaurant, or activity from {request['source']}.
The ₹{request['budget']} budget is a non-negotiable hard limit. Use economical stays, public/shared transport and mostly free activities. Maximum INR allocations: transport ₹{caps['transport']}, accommodation ₹{caps['accommodation']}, food ₹{caps['food']}, activities ₹{caps['activities']}, misc ₹{caps['misc']}. Never claim live availability or quotes.
Return exactly one JSON object with accommodation (name, location, rating, estimated_cost, reason), activities (exactly {request['days']} days with day, morning, afternoon, evening, estimated_cost), budget (transport, accommodation, food, activities, misc, recommendation), and itinerary (title, note). All amounts are INR estimates for the full group.'''
        data, sources = generate_json(prompt, PLAN_SCHEMA); all_sources.extend(sources)
        stay, activities, budget, itinerary = _normalise(data, request)
        attempts.append({"attempt": attempt, "within_budget": budget["within_budget"], "total": budget["total_cost"]})
        destination_only = _destination_only(stay, activities, request["source"])
        if budget["within_budget"] and destination_only or attempt == 3:
            return {"overview": request, "accommodation": stay, "budget": budget, "itinerary": {**itinerary, "days": activities}, "replanning": attempts, "budget_exceeded": not budget["within_budget"], "research": {"enabled": False, "summary": None, "sources": list({s["url"]: s for s in all_sources}.values())}}
        previous_total = budget["total_cost"]
        location_issue = not destination_only
