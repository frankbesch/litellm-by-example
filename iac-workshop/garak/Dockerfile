# NVIDIA garak, a scanner that attacks a model or gateway with known prompts. Built by `make garak`; needs the internet once.
# PyTorch comes from its CPU index first: the default x86 build brings several GB of GPU libraries that this lab cannot use.
FROM python:3.13-slim
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
 && pip install --no-cache-dir garak==0.18.0 \
 && useradd --create-home --uid 65532 scan
USER scan
ENV XDG_DATA_HOME=/home/scan/data XDG_CONFIG_HOME=/home/scan/config XDG_CACHE_HOME=/home/scan/cache
