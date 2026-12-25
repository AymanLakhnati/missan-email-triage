FROM python:3.12-slim
WORKDIR /app
COPY requirements-api.txt requirements-llm.txt ./
RUN pip install --no-cache-dir -r requirements-api.txt -r requirements-llm.txt
COPY triage ./triage
COPY data/clients.csv ./data/clients.csv
COPY api.py .
RUN mkdir storage && useradd -m app && chown -R app /app
USER app
EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
