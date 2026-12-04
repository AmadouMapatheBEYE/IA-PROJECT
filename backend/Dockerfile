FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# workspace/, data/ et notes_M2GL.xlsx sont montés sous /srv (voir docker-compose.yml)
ENV AGENTFLOW_BASE=/srv
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
