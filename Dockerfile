FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/travel_planner.db

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home appuser && mkdir -p /data && chown -R appuser /data /app
USER appuser

EXPOSE 5000

# A single trip can spend three model requests of up to LLM_TIMEOUT each, so
# the worker is given far more than gunicorn's 30 second default. Hosts such
# as Render inject PORT and route to it, so the bind must honour it. One
# worker fits a 512 MB free instance; threads are plentiful because they
# mostly wait on the model API, and spare threads keep /api/health answering
# while plans run, so the host does not restart the instance mid-generation.
# WEB_CONCURRENCY raises the worker count on bigger hosts.
CMD exec gunicorn --bind "0.0.0.0:${PORT:-5000}" --worker-class gthread \
     --workers "${WEB_CONCURRENCY:-1}" --threads 16 --timeout 300 app:app
