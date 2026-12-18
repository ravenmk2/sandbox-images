# syntax=docker/dockerfile:1
ARG BASE_IMAGE=ghcr.io/ravenmk2/sandbox-devenv-base:latest

# Fetch only the target glibc binary, without running target npm scripts under QEMU.
FROM --platform=$BUILDPLATFORM node:26-slim AS opencode
ARG TARGETARCH
ARG TOOLS_CACHE_BUST
RUN --mount=type=cache,target=/root/.npm,sharing=locked \
    set -eu; \
    echo "Resolving OpenCode release: ${TOOLS_CACHE_BUST:-cached}"; \
    case "$TARGETARCH" in \
        amd64) variant=x64-baseline ;; \
        arm64) variant=arm64 ;; \
        *) exit 1 ;; \
    esac; \
    package="@opencode/cli-linux-$variant"; \
    version=$(npm view @opencode/cli@latest version); \
    archive=$(npm pack --ignore-scripts --silent "$package@$version"); \
    tar -xzf "$archive" package/bin/opencode; \
    install -m 755 package/bin/opencode /opencode2

FROM --platform=$BUILDPLATFORM debian:trixie-slim AS downloads
ARG BUILDARCH
RUN --mount=type=cache,id=downloads-apt-cache-${BUILDARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=downloads-apt-lists-${BUILDARCH},target=/var/lib/apt,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        tar

FROM downloads AS tools
ARG TARGETARCH
ARG TOOLS_CACHE_BUST
ARG TOOL_RELEASE_BASE_URL=https://github.com/ravenmk2
RUN --mount=type=cache,id=tools-${TARGETARCH},target=/var/cache/devenv-aio-tools,sharing=locked \
    set -eu; \
    echo "Resolving latest tool releases: ${TOOLS_CACHE_BUST:-cache not busted}"; \
    case "$TARGETARCH" in \
        amd64|arm64) ;; \
        *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    cache=/var/cache/devenv-aio-tools; \
    mkdir -p /out; \
    for project in muxcat barista; do \
        tag="$(curl -fsSL --retry 5 -o /dev/null -w '%{url_effective}' "https://github.com/ravenmk2/${project}/releases/latest")"; \
        tag="${tag##*/}"; \
        version="${tag#v}"; \
        case "$project" in \
            muxcat) asset="muxcat_${version}_linux_${TARGETARCH}.tar.gz" ;; \
            barista) asset="barista-${tag}-linux-${TARGETARCH}.tar.gz" ;; \
        esac; \
        base="${TOOL_RELEASE_BASE_URL}/${project}/releases/download/${tag}"; \
        archive="${cache}/${asset}"; \
        checksums="${cache}/${project}-${tag}-checksums.txt"; \
        if [ ! -f "$archive" ]; then \
            curl -fsSL --retry 5 -o "${archive}.tmp" "$base/$asset"; \
            mv "${archive}.tmp" "$archive"; \
        fi; \
        if [ ! -f "$checksums" ]; then \
            curl -fsSL --retry 5 -o "${checksums}.tmp" "$base/checksums.txt"; \
            mv "${checksums}.tmp" "$checksums"; \
        fi; \
        (cd "$cache" && grep -F "  $asset" "$checksums" | sha256sum -c -); \
        tar -xzf "$archive" -C /out "$project"; \
    done

FROM ${BASE_IMAGE} AS runtime

# Avoid @parcel/watcher deadlock on shared hosts with exhausted inotify instances.
ENV OPENCODE_DISABLE_FILEWATCHER=1 \
    OPENCODE_DISABLE_AUTOUPDATE=1 \
    OPENCODE_DISABLE_MODELS_FETCH=1
COPY --link --from=opencode /opencode2 /usr/local/bin/opencode2
ARG BUILDARCH
ARG TARGETARCH
RUN --network=none --mount=type=tmpfs,target=/tmp \
    set -eu; \
    export HOME=/tmp/home; \
    mkdir -p "$HOME"; \
    opencode2 --version; \
    if [ "$TARGETARCH" = "$BUILDARCH" ]; then \
        timeout -k 5 60 opencode2 --standalone models >/dev/null; \
    fi

COPY --link --from=tools /out/muxcat /out/barista /usr/local/bin/
COPY --chmod=755 dev-env-init /usr/local/bin/
RUN --network=none muxcat --version && barista --version

# Append the extra tools to the inherited guide.
RUN --network=none --mount=type=bind,source=ENVIRONMENT.md,target=/tmp/tools.md \
    test -s "$SANDBOX_GUIDE" && test -s /tmp/tools.md \
    && printf '\n' >> "$SANDBOX_GUIDE" && cat /tmp/tools.md >> "$SANDBOX_GUIDE"
