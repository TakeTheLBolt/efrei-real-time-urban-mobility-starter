# Build depuis la racine du depot : docker build -f data_pipeline/Dockerfile .
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY data_pipeline/requirements.txt data_pipeline/requirements.txt
RUN pip install --no-cache-dir -r data_pipeline/requirements.txt
COPY data_pipeline data_pipeline
COPY database database
COPY starter starter
RUN useradd -r -u 10001 app
USER 10001
CMD ["python", "-m", "data_pipeline.main"]
