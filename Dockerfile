FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir '.[web]'
EXPOSE 8770
CMD ["tgo", "serve", "--host", "0.0.0.0", "--port", "8770"]
