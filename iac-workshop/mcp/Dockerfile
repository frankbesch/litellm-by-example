FROM docker.io/python:3.13.12-slim
RUN pip install --no-cache-dir fastmcp==4.1.3 openai==3.37.0 httpx==0.28.1
WORKDIR /app
COPY server.py data.json ./
