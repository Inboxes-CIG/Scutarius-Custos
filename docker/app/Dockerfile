# Scutarius Custos web app (FastAPI backend + static Vue/ECharts frontend).
# The frontend needs no build step: Vue and ECharts are vendored locally,
# so the image is a plain Python runtime (works fully offline in the LAN).
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    CUSTOS_VERSION=0.2.0

WORKDIR /app

COPY docker/app/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY docker/app/backend ./backend
COPY docker/app/frontend ./frontend

EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --retries=12 --start-period=20s \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=5)" \
  || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080"]
