
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

COPY frontend/ ./frontend/

COPY models/final_xgboost.joblib ./models/final_xgboost.joblib

ENV PYTHONUNBUFFERED=1

ENV PORT=8080

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT}"]
