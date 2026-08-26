from .accommodation_agent import recommend as stay
from .activity_agent import recommend as activities
from .budget_agent import check
from .itinerary_agent import assemble
from services.gemini_service import research_destination

def plan(request):
    research = research_destination(request)
    attempts = []
    for attempt in range(3):
        accommodation = stay(request, attempt)
        activity_plan = activities(request, attempt)
        budget = check(request, accommodation, activity_plan, attempt)
        attempts.append({"attempt": attempt + 1, "within_budget": budget["within_budget"], "total": budget["total_cost"]})
        if budget["within_budget"] or attempt == 2:
            return {"overview": request, "accommodation": accommodation, "budget": budget, "itinerary": assemble(request, accommodation, activity_plan, budget), "replanning": attempts, "budget_exceeded": not budget["within_budget"], "research": research}
