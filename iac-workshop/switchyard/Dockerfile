# The lab's gateway image plus NVIDIA Switchyard, in the version that LiteLLM v1.113.5 declares. Built by `make switchyard`.
FROM docker.litellm.ai/berriai/litellm:v1.113.5@sha256:929120feb76d45552a9514f1b22a30a18d1ba1fbd0518a70dae63be5dc956759
USER root
RUN /app/.venv/bin/python -m ensurepip --upgrade >/dev/null \
 && /app/.venv/bin/python -m pip install --no-cache-dir --no-deps nemo-switchyard==0.4.0a1 \
 && /app/.venv/bin/python -c "from switchyard_rust.libsy import stage_router"
USER 65532
