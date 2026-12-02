# STOCKSENTRY: one container that builds the React app and serves it with FastAPI.

# ---- Stage 1: build the frontend ----
FROM node:22-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: Python runtime ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STOCKSENTRY_ENV=production
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
# Tests are not needed at runtime.
RUN rm -rf tests

# Run as an unprivileged user that can write only the database folder.
RUN useradd --system --uid 10001 --no-create-home stocksentry \
    && chown -R stocksentry /app/backend
USER stocksentry

# Hosting platforms (Render, Railway, Fly) pass the port in $PORT.
# --proxy-headers: read the visitor address from the platform's proxy (used by rate limits).
# The container is only reachable through that proxy on Render.
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
