# ASCOM ConformU, the ASCOM Initiative's conformance checker, for testing Indica's Alpaca devices
# (INDI's indi_alpaca_server). Used by tools/alpaca-conform.sh; runs headless (command line).
# https://github.com/ASCOMInitiative/ConformU
FROM debian:trixie-slim

ARG CONFORMU_VERSION=4.5.3
# The releases publish no checksums; these are of the files this image was first built from.
ARG SHA256_ARM64=8c01fce9447f78e7f076c2279d6f38c7b8f78ef8d3c9f92e78566a61fb778bbc
ARG SHA256_X64=47aa2a6da3e25bca77723efcaa5cd619f2b728c8e060bfeb098da6b5d0a64600
ARG TARGETARCH

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl; \
    case "$TARGETARCH" in \
      arm64) arch=arm64; sum="$SHA256_ARM64" ;; \
      amd64) arch=x64; sum="$SHA256_X64" ;; \
      *) echo "unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/conformu.tar.gz \
      "https://github.com/ASCOMInitiative/ConformU/releases/download/v${CONFORMU_VERSION}/conformu.${CONFORMU_VERSION}.linux-${arch}.tar.gz"; \
    echo "$sum  /tmp/conformu.tar.gz" | sha256sum -c -; \
    mkdir /opt/conformu; \
    tar xzf /tmp/conformu.tar.gz -C /opt/conformu; \
    rm /tmp/conformu.tar.gz; \
    apt-get purge -y curl; apt-get autoremove -y; rm -rf /var/lib/apt/lists/*; \
    useradd --create-home conform

# .NET without ICU (not installed); ConformU keeps its settings in the home directory.
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1
USER conform
WORKDIR /home/conform
ENTRYPOINT ["/opt/conformu/conformu"]
