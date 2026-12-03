FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG REQUIREMENTS_FILE=requirements.txt
COPY requirements*.txt ./
RUN python -m pip install --no-cache-dir -r "$REQUIREMENTS_FILE"
RUN groupadd --system shop && useradd --system --gid shop --create-home shop
COPY --chown=shop:shop . .
RUN mkdir -p /app/frontend/static/uploads && chown -R shop:shop /app/frontend/static/uploads
USER shop
EXPOSE 8000
CMD ["python", "-m", "scripts.container_start"]
