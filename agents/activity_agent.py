ACTIVITIES = {
    "Nature": ("Sunrise nature walk", "Botanical garden or viewpoint", "Golden-hour promenade"),
    "Adventure": ("Guided outdoor activity", "Water sports or cycling", "Open-air market stroll"),
    "Beaches": ("Beach sunrise and breakfast", "Relaxed beach afternoon", "Sunset by the shore"),
    "Historical": ("Old quarter walking tour", "Museum or heritage site", "Historic district at dusk"),
    "Food": ("Neighbourhood breakfast", "Regional lunch tasting", "Local dinner recommendation"),
    "Shopping": ("Artisan market browse", "Independent local shops", "Night market visit"),
    "Culture": ("Local temple or gallery", "Cultural landmark", "Live music or cultural walk"),
}

def recommend(request, attempt=0):
    picks = [ACTIVITIES.get(i, ACTIVITIES["Culture"]) for i in request["interests"]]
    days = []
    activity_cost = max(200, 900 - attempt * 220) * request["travelers"]
    for day in range(1, request["days"] + 1):
        trio = picks[(day - 1) % len(picks)]
        days.append({"day": day, "morning": trio[0], "afternoon": trio[1], "evening": trio[2], "estimated_cost": activity_cost})
    return days
