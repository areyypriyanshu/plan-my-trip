from services.ollama_service import generate_json

def recommend(request, attempt=0):
    data, sources = generate_json(
        f'''
        You are the Accommodation Agent.

        Find a {
            'lower-cost alternative' if attempt else 'best fit'
        } for {request['travelers']} travelers
        in {request['destination']}
        for {request['days']} days,
        budget ₹{request['budget']},
        style {request['travel_style']}.

        Use current Google Search-grounded public information.
        Never claim availability.

        Return:
        {{
            "name": "string",
            "location": "string",
            "rating": number,
            "estimated_cost": number,
            "reason": "string"
        }}

        Cost is full stay INR.
        '''
    )

    required_keys = {
        'name',
        'location',
        'rating',
        'estimated_cost',
        'reason'
    }

    if not required_keys <= data.keys():
        raise ValueError('Incomplete accommodation response.')

    data['rating'] = float(data['rating'])
    data['estimated_cost'] = float(data['estimated_cost'])

    return data, sources