def check(request, accommodation, activities, attempt=0):
    travelers, days = request["travelers"], request["days"]
    transport = max(1200, 2200 * travelers - attempt * 350 * travelers)
    food = max(750, 1050 - attempt * 150) * travelers * days
    activity_total = sum(day["estimated_cost"] for day in activities)
    misc = round((transport + food + activity_total) * .08)
    total = round(accommodation["estimated_cost"] + transport + food + activity_total + misc)
    difference = round(request["budget"] - total)
    return {"transport": transport, "accommodation": accommodation["estimated_cost"], "food": food, "activities": activity_total, "misc": misc, "total_cost": total, "budget": request["budget"], "remaining": difference, "within_budget": difference >= 0, "recommendation": "Budget is on track." if difference >= 0 else "Try a lower-cost stay and fewer paid activities."}
