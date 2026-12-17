# STOCKSENTRY API for Render (the frontend is deployed separately on Vercel).
# Build from the repository root:  docker build -f FULL_CODE/deploy/Dockerfile .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/FULL_CODE/backend
COPY FULL_CODE/backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY FULL_CODE/backend/ ./
# Tests are not needed at runtime. Build the database from the R1 serving bundle now,
# so the server starts in seconds with the data in place (no load at start-up).
RUN rm -rf tests \
    && STOCKSENTRY_ENV=test STOCKSENTRY_SEED_DEMO=false python -m app.services.r1_bundle

# Run as an unprivileged user that can write only this folder (the SQLite file lives here).
RUN useradd --system --uid 10001 --no-create-home stocksentry \
    && chown -R stocksentry /app/FULL_CODE/backend
USER stocksentry

ENV STOCKSENTRY_ENV=production PORT=8000
EXPOSE 8000
# --proxy-headers: read the visitor address from Render's proxy (used by the rate limits).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
