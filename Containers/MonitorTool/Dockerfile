FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY monitor.py visualize.py webapp.py context.py ./
COPY web ./web

ENV PYTHONUNBUFFERED=1
CMD ["python", "monitor.py"]
