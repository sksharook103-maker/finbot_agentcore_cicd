# ARM64 image for Amazon Bedrock AgentCore.
# AgentCore runtimes require linux/arm64 and expect the container to serve
# /invocations + /ping on port 8080 — BedrockAgentCoreApp.run() does that.
FROM --platform=linux/arm64 python:3.12-slim

# uv: fast dependency installer (copied from the official image)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install prod dependencies first for better layer caching.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy the application source.
COPY . .

EXPOSE 8080

# Start the AgentCore app (serves /invocations and /ping on :8080).
CMD ["uv", "run", "--no-dev", "agentcore_runtime.py"]
