from services.ollama_service import generate_json

def check(request, accommodation, activities, attempt=0):
    activities_cost = sum(
        x['estimated_cost']
        for x in activities
    )

    data, sources = generate_json(
        f'''
        You are the Budget Agent.

        Estimate a trip to {request['destination']}
        for {request['travelers']} people
        over {request['days']} days.

        Stated budget: ₹{request['budget']}
        Accommodation: ₹{accommodation['estimated_cost']}
        Activities: ₹{activities_cost}

        Return:
        {{
            "transport": number,
            "accommodation": number,
            "food": number,
            "activities": number,
            "misc": number,
            "total_cost": number,
            "budget": number,
            "remaining": number,
            "within_budget": boolean,
            "recommendation": "string"
        }}

        Values are INR estimates.
        Total is the component sum.
        Remaining is budget minus total.
        '''
    )

    keys = {
        'transport',
        'accommodation',
        'food',
        'activities',
        'misc',
        'total_cost',
        'budget',
        'remaining',
        'within_budget',
        'recommendation'
    }

    if not keys <= data.keys():
        raise ValueError('Incomplete budget response.')

    for key in keys - {'within_budget', 'recommendation'}:
        data[key] = float(data[key])

    return data, sources