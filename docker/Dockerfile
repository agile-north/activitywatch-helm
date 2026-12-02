# Build the exact Rust server submodule used in ActivityWatch v0.14.3.
FROM node:22-bookworm-slim AS node
FROM rust:1-bookworm AS builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential pkg-config libssl-dev ca-certificates git make perl && \
    rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
WORKDIR /src
ARG AW_REVISION=113752ddbf27fd323dc930907b67030c7a647413
RUN git init && git remote add origin https://github.com/ActivityWatch/aw-server-rust.git && \
    git fetch --depth=1 origin "$AW_REVISION" && git checkout --detach FETCH_HEAD && \
    git submodule update --init --recursive
RUN make aw-webui && cargo build --release --locked --bin aw-server --bin aw-sync
FROM debian:bookworm-slim
LABEL org.opencontainers.image.source="https://github.com/agile-north/activitywatch-helm" \
      org.opencontainers.image.description="ActivityWatch Rust server and aw-sync" \
      org.opencontainers.image.version="0.14.3"
RUN apt-get update && apt-get install -y --no-install-recommends libssl3 ca-certificates curl && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd -g 10001 aw && useradd -u 10001 -g 10001 -m -s /usr/sbin/nologin aw && \
    mkdir -p /home/aw/.local/share/activitywatch /home/aw/.config/activitywatch /sync && \
    chown -R aw:aw /home/aw /sync
COPY --from=builder /src/target/release/aw-server /usr/local/bin/aw-server-rust
COPY --from=builder /src/target/release/aw-sync /usr/local/bin/aw-sync
COPY --from=builder /src/aw-webui/dist /usr/local/share/aw-webui
USER 10001:10001
ENV HOME=/home/aw
WORKDIR /home/aw
EXPOSE 5600
CMD ["aw-server-rust", "--host", "0.0.0.0"]
