FROM python:3.12.8-slim
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["sh", "-c", "python -m pytest -q && python -m bondpricer.cli data/sample_bonds.json && python -m bondpricer.benchmark"]
