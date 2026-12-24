FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=80

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python -m py_compile web_server.py src/analytics_web.py

EXPOSE 80

CMD ["sh", "-c", "exec python web_server.py"]
