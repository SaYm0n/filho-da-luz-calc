FROM python:3.12.16-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
# Só wheels binárias: o build falha se alguma dependência exigir compilação.
RUN pip install --only-binary=:all: .

FROM base AS prod
# Commit exato em produção, exposto em GET /source (AGPL).
ARG GIT_COMMIT=desconhecido
ENV GIT_COMMIT=$GIT_COMMIT
COPY LICENSE ./
RUN useradd --system --uid 10001 calc
USER calc
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
