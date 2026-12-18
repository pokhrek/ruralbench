# One image, two entry points: the import job and the admin service.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY rb ./rb
ARG APP_VERSION=dev
ENV RB_APP_VERSION=$APP_VERSION RB_BACKEND=bigquery
# Admin service (default). The job overrides the command with: python -m rb.importer ...
CMD exec uvicorn rb.admin.app:app --host 0.0.0.0 --port ${PORT:-8080}
