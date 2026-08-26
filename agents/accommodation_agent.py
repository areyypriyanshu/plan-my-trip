def recommend(request, attempt=0):
    nights = request["days"] - 1
    style = request["travel_style"].lower()
    per_night = {"budget": 1450, "balanced": 2700, "luxury": 5600}.get(style, 2700)
    per_night = max(800, per_night - attempt * 350)
    cost = per_night * max(1, nights)
    return {
        "name": "Seabreeze Stay" if "beach" in [x.lower() for x in request["interests"]] else "The Local Courtyard",
        "location": f"Central {request['destination']} — easy access to local transport",
        "rating": 4.4,
        "estimated_cost": cost,
        "reason": "A practical, well-reviewed base chosen to keep commute time and stay costs under control." if not attempt else "A lower-cost alternative selected during budget re-planning.",
    }
