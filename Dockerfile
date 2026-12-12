FROM node:24-bookworm-slim AS ui
WORKDIR /app
COPY package*.json tsconfig.json ./
RUN npm ci --no-audit --no-fund
COPY frontend frontend
COPY task2-inbox-agent task2-inbox-agent
RUN npm run build && npm prune --omit=dev --no-audit
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=ui /usr/local/bin/node /usr/local/bin/node
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=ui /app/frontend/dist frontend/dist
COPY --from=ui /app/node_modules node_modules
RUN mkdir -p data && chown 10001 data
USER 10001
EXPOSE 8000
CMD ["bash","scripts/start.sh"]
