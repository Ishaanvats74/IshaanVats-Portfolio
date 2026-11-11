FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home api
COPY app ./app
COPY scripts ./scripts
RUN mkdir uploads && chown api:api uploads
USER api
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
