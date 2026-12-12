FROM mcr.microsoft.com/devcontainers/base:bookworm
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python-is-python3 \
    && rm -rf /var/lib/apt/lists/*
USER vscode
