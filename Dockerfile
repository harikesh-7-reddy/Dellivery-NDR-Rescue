FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DB_PATH=/data/rescue.db BIND=0.0.0.0 PORT=8000
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && mkdir -p /data
COPY server.py agent.py engine.py policy.py pilot_pins.py tms.py storage.py voice.py container_start.py ./
COPY migrations ./migrations
COPY static ./static
EXPOSE 8000
CMD ["python","container_start.py"]
