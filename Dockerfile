# Runs on the architecture of the builder: installing packages under emulation takes more than 8 minutes.
FROM --platform=$BUILDPLATFORM python:3.14-slim AS build

ARG TARGETARCH
WORKDIR /src

RUN python -m pip install --no-cache-dir uv

COPY pyproject.toml README.md LICENSE ./
COPY pystagram_mcp ./pystagram_mcp

RUN case "$TARGETARCH" in \
        amd64) platform=x86_64-manylinux_2_28 ;; \
        arm64) platform=aarch64-manylinux_2_28 ;; \
        *) echo "Unsupported architecture: $TARGETARCH" && exit 1 ;; \
    esac \
    && uv build --wheel --out-dir /dist \
    && uv pip install --no-cache --compile-bytecode --python-platform "$platform" --only-binary :all: --target /install /dist/*.whl


FROM python:3.14-slim

LABEL io.modelcontextprotocol.server.name="io.github.MatthieuThib/pystagram-mcp"

COPY --from=build /install /app
RUN useradd --uid 1000 --create-home app && install -d -o app -g app -m 700 /config

# Named volumes mounted on /config take the owner of the directory.
ENV PYTHONPATH=/app PYSTAGRAM_CONFIG_DIR=/config
USER app

ENTRYPOINT ["python", "-m", "pystagram_mcp"]
