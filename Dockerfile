FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir flask

COPY app.py .
COPY static/ static/

RUN mkdir -p /app/data

EXPOSE 4797

CMD ["python", "app.py"]
