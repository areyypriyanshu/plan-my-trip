import json, os

class GeminiServiceError(Exception): pass

def generate_json(prompt):
    key=os.getenv('GEMINI_API_KEY')
    if not key: raise GeminiServiceError('Gemini is not configured.')
    try:
        from google import genai
        from google.genai import types
        response=genai.Client(api_key=key).models.generate_content(model=os.getenv('GEMINI_MODEL','gemini-2.5-flash'),contents=prompt+' Return valid JSON only, with no Markdown.',config=types.GenerateContentConfig(response_mime_type='application/json',tools=[types.Tool(google_search=types.GoogleSearch())]))
        data=json.loads(response.text); sources=[]; seen=set(); metadata=getattr(response.candidates[0],'grounding_metadata',None) if response.candidates else None
        for chunk in getattr(metadata,'grounding_chunks',[]) or []:
            web=getattr(chunk,'web',None); url=getattr(web,'uri',None)
            if url and url not in seen: sources.append({'title':getattr(web,'title',None) or 'Travel source','url':url}); seen.add(url)
        return data,sources
    except Exception as exc: raise GeminiServiceError('Gemini could not generate this itinerary right now.') from exc
