FROM docker.io/python:3.13.12-slim
RUN pip install --no-cache-dir fastmcp==4.2.10 openai==3.71.0 httpx==0.29.0
WORKDIR /app
COPY server.py data.json ./
