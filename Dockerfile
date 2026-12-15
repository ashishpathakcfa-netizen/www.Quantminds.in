FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_SOURCE=fyers \
    PUBLIC_VIEW_MODE=true \
    SERVER_PORT=8050

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY static ./static
COPY run_server.py .
COPY fii_dii_history.json .

EXPOSE 8050

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; p = os.getenv('PORT', os.getenv('SERVER_PORT', '8050')); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health')" || exit 1

CMD ["python", "run_server.py"]
