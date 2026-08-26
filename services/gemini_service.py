import json, os

class GeminiServiceError(Exception): pass

def generate_json(prompt):
    key=os.getenv('GEMINI_API_KEY')
    if not key: raise GeminiServiceError('Gemini is not configured.')
    try:
        from google import genai
        client=genai.Client(api_key=key)
        interaction=client.interactions.create(
            model=os.getenv('GEMINI_MODEL','gemini-3.6-flash'),
            input=prompt+' Return valid JSON only, with no Markdown.',
            tools=[{'type':'google_search'}],
        )
        text=getattr(interaction,'output_text','').strip()
        if text.startswith('```'):
            text=text.split('\n',1)[1].rsplit('```',1)[0].strip()
        data=json.loads(text); sources=[]; seen=set()
        for step in getattr(interaction,'steps',[]) or []:
            for block in getattr(step,'content',[]) or []:
                for annotation in getattr(block,'annotations',[]) or []:
                    url=getattr(annotation,'url',None)
                    if url and url not in seen:
                        sources.append({'title':getattr(annotation,'title',None) or 'Travel source','url':url}); seen.add(url)
        return data,sources
    except Exception as exc: raise GeminiServiceError('Gemini could not generate this itinerary right now.') from exc
