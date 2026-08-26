def assemble(request, accommodation, activities, budget):
    return {"title": f"{request['days']}-day {request['destination']} field guide", "days": activities, "note": "Built around a comfortable pace, with room to swap stops based on weather and energy."}
