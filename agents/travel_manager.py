"""One local Ollama request, structured into inspectable agent outputs."""
from services.ollama_service import generate_json

PLAN_SCHEMA = {
    "type": "object",
    "required": ["accommodation", "activities", "budget", "itinerary", "planning_attempts"],
    "properties": {
        "accommodation": {"type": "object", "required": ["name", "location", "rating", "estimated_cost", "reason"], "properties": {"name": {"type": "string"}, "location": {"type": "string"}, "rating": {"type": "number"}, "estimated_cost": {"type": "number"}, "reason": {"type": "string"}}},
        "activities": {"type": "array", "items": {"type": "object", "required": ["day", "morning", "afternoon", "evening", "estimated_cost"], "properties": {"day": {"type": "integer"}, "morning": {"type": "string"}, "afternoon": {"type": "string"}, "evening": {"type": "string"}, "estimated_cost": {"type": "number"}}}},
        "budget": {"type": "object", "required": ["transport", "accommodation", "food", "activities", "misc", "total_cost", "budget", "remaining", "within_budget", "recommendation"], "properties": {"transport": {"type": "number"}, "accommodation": {"type": "number"}, "food": {"type": "number"}, "activities": {"type": "number"}, "misc": {"type": "number"}, "total_cost": {"type": "number"}, "budget": {"type": "number"}, "remaining": {"type": "number"}, "within_budget": {"type": "boolean"}, "recommendation": {"type": "string"}}},
        "itinerary": {"type": "object", "required": ["title", "note"], "properties": {"title": {"type": "string"}, "note": {"type": "string"}}},
        "planning_attempts": {"type": "integer", "minimum": 1, "maximum": 3}
    }
}

def plan(request):
    caps = {"transport": round(request["budget"] * .20), "accommodation": round(request["budget"] * .25), "food": round(request["budget"] * .30), "activities": round(request["budget"] * .15), "misc": round(request["budget"] * .10)}
    prompt=f'''You are the Travel Manager Agent coordinating Accommodation, Activity, Budget and Itinerary roles. Trip: {request['source']} to {request['destination']}, {request['start_date']} to {request['end_date']}, {request['days']} days, {request['travelers']} travelers, budget ₹{request['budget']}, style {request['travel_style']}, interests {', '.join(request['interests'])}. Use your travel knowledge for place-specific suggestions. The ₹{request['budget']} budget is a non-negotiable hard limit: choose economical stays, public/shared transport and mostly free activities. Use these maximum category allocations in INR: transport ₹{caps['transport']}, accommodation ₹{caps['accommodation']}, food ₹{caps['food']}, activities ₹{caps['activities']}, misc ₹{caps['misc']}. Before returning, add every budget component. If a plan cannot be made within the limit, set within_budget to false and remaining to a negative value; never state that an over-budget plan has money remaining. Never claim live availability or quotes.
Return exactly one JSON object: {{"accommodation":{{"name":"string","location":"string","rating":number,"estimated_cost":number,"reason":"string"}},"activities":[{{"day":1,"morning":"string","afternoon":"string","evening":"string","estimated_cost":number}}],"budget":{{"transport":number,"accommodation":number,"food":number,"activities":number,"misc":number,"total_cost":number,"budget":number,"remaining":number,"within_budget":boolean,"recommendation":"string"}},"itinerary":{{"title":"string","note":"string"}},"planning_attempts":number}}. Include exactly {request['days']} activity days. All amounts are full-group INR estimates. planning_attempts is 1, 2, or 3.'''
    data,sources=generate_json(prompt, PLAN_SCHEMA)
    required={'accommodation','activities','budget','itinerary','planning_attempts'}
    if not required<=data.keys() or not isinstance(data['activities'],list) or len(data['activities'])!=request['days']: raise ValueError('Travel Manager returned an incomplete response.')
    stay,budget=data['accommodation'],data['budget']
    for key in ('rating','estimated_cost'): stay[key]=float(stay[key])
    for day in data['activities']: day['estimated_cost']=float(day['estimated_cost'])
    for key in ('transport','accommodation','food','activities','misc','total_cost','budget','remaining'): budget[key]=float(budget[key])
    # Budget Agent is the deterministic constraint checker: never trust an LLM's arithmetic.
    budget['accommodation'] = stay['estimated_cost']
    budget['activities'] = sum(day['estimated_cost'] for day in data['activities'])
    budget['budget'] = float(request['budget'])
    budget['total_cost'] = round(sum(budget[key] for key in ('transport','accommodation','food','activities','misc')))
    budget['remaining'] = round(budget['budget'] - budget['total_cost'])
    budget['within_budget'] = budget['remaining'] >= 0
    if not budget['within_budget']:
        budget['recommendation'] = 'This estimate exceeds the stated budget. Choose a lower-cost stay, transport option, or fewer paid activities.'
    attempts=max(1,min(3,int(data['planning_attempts'])))
    return {'overview':request,'accommodation':stay,'budget':budget,'itinerary':{**data['itinerary'],'days':data['activities']},'replanning':[{'attempt':n,'within_budget':budget['within_budget'],'total':budget['total_cost']} for n in range(1,attempts+1)],'budget_exceeded':not budget['within_budget'],'research':{'enabled':False,'summary':None,'sources':sources}}
