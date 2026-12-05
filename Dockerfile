FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY app ./app
COPY dbt ./dbt
RUN pip install --no-cache-dir .
ENV PYTHONPATH=/app/src
EXPOSE 8000 8501
CMD ["uvicorn", "secopgraph.api:app", "--host", "0.0.0.0", "--port", "8000"]
