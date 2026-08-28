from services.ollama_service import generate_json

def assemble(request, accommodation, activities, budget):
    data, sources = generate_json(
        f'''
        You are the Itinerary Agent.

        Synthesize this destination {request['destination']},
        stay {accommodation['name']},
        activities {activities},
        and budget {budget}.

        Return:
        {{
            "title": "string",
            "note": "string",
            "days": {activities}
        }}

        Preserve the given days exactly;
        do not invent booking claims.
        '''
    )

    if not {'title', 'note', 'days'} <= data.keys():
        raise ValueError('Incomplete itinerary response.')

    return data, sources