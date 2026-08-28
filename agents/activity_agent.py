from services.ollama_service import generate_json

def recommend(request, attempt=0):
    data, sources = generate_json(
        f'''
        You are the Activity Agent.

        Create exactly {request['days']} days in {request['destination']}
        for interests {', '.join(request['interests'])}.

        {'Prioritize low-cost experiences.' if attempt else ''}

        Use current public Google Search-grounded information.

        Return:
        {{
            "days": [
                {{
                    "day": 1,
                    "morning": "string",
                    "afternoon": "string",
                    "evening": "string",
                    "estimated_cost": number
                }}
            ]
        }}

        Cost is group INR.
        '''
    )

    days = data.get('days')

    if not isinstance(days, list) or len(days) != request['days']:
        raise ValueError('Incomplete activity response.')

    for day in days:
        day['estimated_cost'] = float(day['estimated_cost'])

    return days, sources