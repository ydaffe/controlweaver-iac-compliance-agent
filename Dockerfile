FROM python:3.13-slim AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir ".[api,mcp,openai,anthropic,bedrock,postgres]"

FROM python:3.13-slim
# git creates the fix branches
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /venv /venv
ENV PATH=/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    COPILOT_STATE_DIR=/data \
    COPILOT_WORKSPACE=/workspace \
    COPILOT_TOKENS_FILE=/etc/copilot/tokens.json
RUN install -d -o 65532 -g 65532 /data
USER 65532:65532
EXPOSE 8080
CMD ["uvicorn", "--factory", "compliance_copilot.api:from_env", "--host", "0.0.0.0", "--port", "8080"]
