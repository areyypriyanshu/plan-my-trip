"""One grounded Gemini request, structured into inspectable agent outputs."""
from services.gemini_service import generate_json

def plan(request):
    prompt=f'''You are the Travel Manager Agent coordinating Accommodation, Activity, Budget and Itinerary roles. Trip: {request['source']} to {request['destination']}, {request['start_date']} to {request['end_date']}, {request['days']} days, {request['travelers']} travelers, budget ₹{request['budget']}, style {request['travel_style']}, interests {', '.join(request['interests'])}. Use Google Search grounding for current place-specific public information. Internally revise the stay and paid activities if the budget does not fit. Never claim live availability or quotes.
Return exactly one JSON object: {{"accommodation":{{"name":"string","location":"string","rating":number,"estimated_cost":number,"reason":"string"}},"activities":[{{"day":1,"morning":"string","afternoon":"string","evening":"string","estimated_cost":number}}],"budget":{{"transport":number,"accommodation":number,"food":number,"activities":number,"misc":number,"total_cost":number,"budget":number,"remaining":number,"within_budget":boolean,"recommendation":"string"}},"itinerary":{{"title":"string","note":"string"}},"planning_attempts":number}}. Include exactly {request['days']} activity days. All amounts are full-group INR estimates. planning_attempts is 1, 2, or 3.'''
    data,sources=generate_json(prompt)
    required={'accommodation','activities','budget','itinerary','planning_attempts'}
    if not required<=data.keys() or not isinstance(data['activities'],list) or len(data['activities'])!=request['days']: raise ValueError('Travel Manager returned an incomplete response.')
    stay,budget=data['accommodation'],data['budget']
    for key in ('rating','estimated_cost'): stay[key]=float(stay[key])
    for day in data['activities']: day['estimated_cost']=float(day['estimated_cost'])
    for key in ('transport','accommodation','food','activities','misc','total_cost','budget','remaining'): budget[key]=float(budget[key])
    attempts=max(1,min(3,int(data['planning_attempts'])))
    return {'overview':request,'accommodation':stay,'budget':budget,'itinerary':{**data['itinerary'],'days':data['activities']},'replanning':[{'attempt':n,'within_budget':budget['within_budget'],'total':budget['total_cost']} for n in range(1,attempts+1)],'budget_exceeded':not budget['within_budget'],'research':{'enabled':True,'summary':'Generated in one Gemini request using current Google Search-grounded travel research.','sources':sources[:8]}}
