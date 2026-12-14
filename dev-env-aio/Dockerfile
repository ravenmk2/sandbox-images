# syntax=docker/dockerfile:1
# 维护要求：优化构建缓存命中率。将体积大、变化少的依赖放在独立阶段或靠前的层，
# 将频繁更新的工具和本地脚本留到最后合并。TOOLS_CACHE_BUST 仅用于 tools 阶段。
# GitHub Actions 默认不保留 BuildKit 缓存挂载，跨构建复用应优先依靠镜像层缓存。

FROM python:3.14-slim-trixie AS python-base
FROM ghcr.io/astral-sh/uv:latest AS uv
FROM node:24-slim AS node24
FROM node:26-slim AS node26
FROM eclipse-temurin:8-jdk AS temurin8
FROM eclipse-temurin:25-jdk AS temurin25
FROM mysql:8.4 AS mysql

# Download and unpack on the builder. Only the selected artifacts depend on TARGETARCH.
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
        tar \
        unzip

# The official MiSans fonts and license are shared by all target architectures.
FROM downloads AS misans
WORKDIR /tmp/misans
RUN set -eu; \
    base=https://hyperos.mi.com/font-download; \
    curl -fsSL --retry 5 -o MiSans.zip "$base/MiSans.zip"; \
    curl -fsSL --retry 5 -o LICENSE.pdf \
        "$base/MiSans%E5%AD%97%E4%BD%93%E7%9F%A5%E8%AF%86%E4%BA%A7%E6%9D%83%E8%AE%B8%E5%8F%AF%E5%8D%8F%E8%AE%AE.pdf"; \
    printf '%s\n' \
        'b6aa1fc827035922612df8edf36e5609bca1c5441e25cd57572204569b7b81d9  MiSans.zip' \
        '4a93a27cd2bd81b3b5ecfd0a853144a876fa26938a93a68443c67d74172fcb86  LICENSE.pdf' > checksums; \
    sha256sum -c checksums; \
    mkdir -p /out/fonts/misans /out/doc/misans; \
    unzip -qj MiSans.zip 'MiSans/ttf/MiSans-Regular.ttf' 'MiSans/ttf/MiSans-Bold.ttf' \
        'MiSans/*/MiSansVF.ttf' -d /out/fonts/misans; \
    chmod 644 /out/fonts/misans/*.ttf; \
    mv LICENSE.pdf /out/doc/misans/; \
    rm MiSans.zip

FROM downloads AS tools
ARG TARGETARCH
ARG TOOLS_CACHE_BUST
ARG TOOL_RELEASE_BASE_URL=https://github.com/ravenmk2
RUN --mount=type=cache,id=tools-${TARGETARCH},target=/var/cache/dev-env-aio-tools,sharing=locked \
    set -eu; \
    echo "Resolving latest tool releases: ${TOOLS_CACHE_BUST:-cache not busted}"; \
    case "$TARGETARCH" in \
        amd64|arm64) ;; \
        *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    cache=/var/cache/dev-env-aio-tools; \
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

FROM downloads AS mat
ARG TARGETARCH
ARG MAT_DOWNLOAD_BASE_URL=https://download.eclipse.org/mat
RUN --mount=type=cache,id=mat-1.17.0-${TARGETARCH},target=/var/cache/dev-env-aio-mat,sharing=locked \
    set -eu; \
    case "$TARGETARCH" in \
        amd64) mat_arch=x86_64 ;; \
        arm64) mat_arch=aarch64 ;; \
        *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    archive=/var/cache/dev-env-aio-mat/MemoryAnalyzer-1.17.0.20260601-linux.gtk.${mat_arch}.zip; \
    if [ ! -f "$archive" ]; then \
        curl -fsSL --retry 5 -o "${archive}.tmp" \
            "${MAT_DOWNLOAD_BASE_URL}/1.17.0/rcp/MemoryAnalyzer-1.17.0.20260601-linux.gtk.${mat_arch}.zip"; \
        mv "${archive}.tmp" "$archive"; \
    fi; \
    mkdir /out; \
    unzip -q "$archive" -d /out; \
    mv /out/mat /out/eclipse-mat; \
    chmod +x /out/eclipse-mat/MemoryAnalyzer /out/eclipse-mat/ParseHeapDump.sh

FROM downloads AS maven
ARG MAVEN_VERSION=3.10.2
ARG MAVEN_SHA512=57d2db6b37e7582119137ade544557bba741b29e62109ef81539a2bdfd6d0e641fdd5d8edb014af1816d0510deac6fac8f347433b3a1aa36316ba85aa77b8119
RUN --mount=type=cache,id=maven-${MAVEN_VERSION},target=/var/cache/dev-env-aio-maven,sharing=locked \
    set -eu; \
    cache=/var/cache/dev-env-aio-maven; \
    asset="apache-maven-${MAVEN_VERSION}-bin.tar.gz"; \
    archive="${cache}/${asset}"; \
    if [ ! -f "$archive" ]; then \
        curl -fsSL --retry 5 -o "${archive}.tmp" \
            "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/${MAVEN_VERSION}/${asset}"; \
        mv "${archive}.tmp" "$archive"; \
    fi; \
    (cd "$cache" && echo "${MAVEN_SHA512}  ${asset}" | sha512sum -c -); \
    mkdir /out; \
    tar -xzf "$archive" -C /out; \
    mv "/out/apache-maven-${MAVEN_VERSION}" /out/maven

FROM downloads AS gradle
ARG GRADLE_VERSION=9.9.3
ARG GRADLE_SHA256=4f2135b741f272acc88c168a52202a0a63fceee0cd61ee753da79694cd2b1e4b
ARG GRADLE_DOWNLOAD_BASE_URL=https://services.gradle.org/distributions
RUN --mount=type=cache,id=gradle-${GRADLE_VERSION},target=/var/cache/dev-env-aio-gradle,sharing=locked \
    set -eu; \
    cache=/var/cache/dev-env-aio-gradle; \
    asset="gradle-${GRADLE_VERSION}-bin.zip"; \
    archive="${cache}/${asset}"; \
    if [ ! -f "$archive" ]; then \
        curl -fsSL --retry 5 -o "${archive}.tmp" \
            "${GRADLE_DOWNLOAD_BASE_URL}/${asset}"; \
        mv "${archive}.tmp" "$archive"; \
    fi; \
    (cd "$cache" && echo "${GRADLE_SHA256}  ${asset}" | sha256sum -c -); \
    mkdir /out; \
    unzip -q "$archive" -d /out; \
    mv "/out/gradle-${GRADLE_VERSION}" /out/gradle

FROM downloads AS container-tools
ARG TARGETARCH
RUN set -eu; \
    case "$TARGETARCH" in \
        amd64) kubectl_sha=dbb78632a3ce9f64c5dbe98bf4200d3063ef67f806745cdf95caf0e1497f4ca8; \
               yq_sha=6e92be74575f4a03255b0aff9f7fcba37071a26c955387d4f62ca21ed4e190e9 ;; \
        arm64) kubectl_sha=266da77a984d697e61062c7e37ddfee81b95804913ea7e564a9188a04784d871; \
               yq_sha=69d0349df0e6b6bcedc7261d4672c09169505fbbbce277e4a20dcec8ee7580e9 ;; \
        *) exit 1 ;; \
    esac; \
    mkdir /out; \
    curl -fsSL --retry 5 -o /out/kubectl "https://dl.k8s.io/release/v1.37.4/bin/linux/${TARGETARCH}/kubectl"; \
    curl -fsSL --retry 5 -o /out/yq "https://github.com/mikefarah/yq/releases/download/v4.55.1/yq_linux_${TARGETARCH}"; \
    printf '%s  /out/kubectl\n%s  /out/yq\n' "$kubectl_sha" "$yq_sha" > /tmp/checksums; \
    sha256sum -c /tmp/checksums; \
    chmod 755 /out/*

# Shared by both architectures. Review the total size before changing the model (512 MB limit).
FROM downloads AS whisper-model
WORKDIR /model
COPY whisper.sha256 .
RUN set -eu; \
    url=https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120; \
    remaining=512000000; \
    while read -r _ file; do \
        test "$remaining" -gt 0; \
        curl -fsSL --retry 5 --max-filesize "$remaining" -o "$file" "$url/$file?download=true"; \
        remaining=$((remaining - $(stat -c %s "$file"))); \
    done < whisper.sha256; \
    sha256sum -c whisper.sha256

# Stage only the new packages. Merging this prefix into /usr/local keeps pip3 and python aligned.
FROM python-base AS python-deps
ARG TARGETARCH
COPY requirements.txt /tmp/requirements.txt
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,id=uv-${TARGETARCH},target=/root/.cache/uv \
    uv pip install --system --prefix /out --link-mode=copy --only-binary :all: -r /tmp/requirements.txt

# MinerU's forks of pptx and magika would overwrite the global Office libraries.
FROM python-base AS mineru-deps
ARG TARGETARCH
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,id=uv-${TARGETARCH},target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/mineru \
    && uv pip install --python /opt/mineru/bin/python --link-mode=copy \
        --only-binary :all: --no-binary jieba mineru==4.4.6 \
    && uv pip check --python /opt/mineru/bin/python

FROM python-base AS playwright
ARG TARGETARCH
ARG PLAYWRIGHT_VERSION=1.66.0
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,id=uv-${TARGETARCH},target=/root/.cache/uv \
    uv pip install --system --prefix /out --link-mode=copy --only-binary :all: "playwright==${PLAYWRIGHT_VERSION}"

FROM playwright AS chromium
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && PYTHONPATH=/out/lib/python3.14/site-packages PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
        python -m playwright install chromium

FROM python-base AS runtime
ARG TARGETARCH

RUN --mount=type=cache,id=runtime-apt-cache-${TARGETARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=runtime-apt-lists-${TARGETARCH},target=/var/lib/apt,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash-completion \
        bind9-dnsutils \
        bind9-host \
        binutils \
        build-essential \
        ca-certificates \
        curl \
        docker-buildx \
        docker-cli \
        docker-compose \
        fd-find \
        ffmpeg \
        file \
        fontconfig \
        fonts-liberation \
        fonts-noto-cjk \
        fonts-noto-color-emoji \
        fonts-wqy-zenhei \
        fzf \
        git \
        git-lfs \
        htop \
        iproute2 \
        jq \
        less \
        libasound2t64 \
        libatomic1 \
        libgbm1 \
        libgomp1 \
        libgtk-3-0t64 \
        libncurses6 \
        libnss3 \
        libssl3t64 \
        libstdc++6 \
        libtinfo6 \
        netcat-openbsd \
        openssh-client \
        p11-kit \
        pandoc \
        pkg-config \
        poppler-utils \
        procps \
        redis-tools \
        ripgrep \
        skopeo \
        socat \
        strace \
        tcpdump \
        tesseract-ocr \
        tesseract-ocr-chi-sim \
        tesseract-ocr-eng \
        tree \
        tzdata \
        unzip \
        vim \
        wget \
        xz-utils \
        zip \
    && git lfs install --system

COPY --link --from=misans /out/ /usr/local/share/
RUN --network=none set -eu; \
    fc-cache -f; \
    fc-list --format='%{family[0]}\n' > /tmp/font-families; \
    for family in 'MiSans' 'MiSans VF' 'Noto Sans CJK SC' 'Noto Serif CJK SC' \
        'Noto Sans CJK TC' 'Noto Sans CJK HK' 'Noto Sans CJK JP' 'Noto Sans CJK KR'; do \
        grep -Fx "$family" /tmp/font-families; \
    done; \
    rm /tmp/font-families

ENV MINERU_MODEL_SOURCE=local \
    MINERU_TELEMETRY_DISABLED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    WHISPER_MODEL_DIR=/opt/models/faster-whisper-small
COPY --link --from=whisper-model /model/ /opt/models/faster-whisper-small/
COPY --link --from=chromium /opt/ms-playwright/ /opt/ms-playwright/
COPY --link --from=playwright /out/ /usr/local/
COPY --link --from=python-deps /out/ /usr/local/
COPY --link --from=container-tools /out/ /usr/local/bin/

ARG BUILDARCH
RUN --network=none --mount=type=bind,source=smoke.py,target=/tmp/smoke.py \
    --mount=type=tmpfs,target=/root/.cache \
    set -eu; \
    for cmd in file redis-cli socat strace tcpdump pandoc pdftotext playwright; do \
        command -v "$cmd"; \
    done; \
    test "$(pip3 --version)" = "$(python -m pip --version)"; \
    pip3 check; \
    docker --version; \
    docker compose version; \
    docker buildx version; \
    if command -v dockerd; then exit 1; fi; \
    kubectl version --client; \
    skopeo --version; \
    yq --version; \
    tesseract --list-langs > /tmp/languages; \
    grep -x chi_sim /tmp/languages; \
    grep -x eng /tmp/languages; \
    rm /tmp/languages; \
    python3 -B /tmp/smoke.py

COPY --link --from=mineru-deps /opt/mineru/ /opt/mineru/
COPY --chmod=755 mineru-cli /usr/local/bin/mineru
RUN ln -s mineru /usr/local/bin/mineru-kit \
    && ln -s mineru /usr/local/bin/mineru-python
RUN --network=none --mount=type=bind,source=smoke-docs.py,target=/tmp/smoke-docs.py \
    --mount=type=tmpfs,target=/root \
    PYTHONDONTWRITEBYTECODE=1 python3 /tmp/smoke-docs.py

COPY --link --from=mat /out/eclipse-mat /opt/eclipse-mat
COPY --link --from=maven /out/maven /opt/maven
COPY --link --from=gradle /out/gradle /opt/gradle
COPY --link --from=mysql /usr/bin/mysql /opt/mysql-client/bin/mysql
COPY --link --from=temurin8 /opt/java/openjdk/ /opt/temurin-8/
COPY --link --from=temurin25 /opt/java/openjdk/ /opt/temurin-25/
COPY --link --from=node24 /usr/local/ /opt/node-24/
COPY --link --from=node26 /usr/local/ /opt/node-26/
COPY --link --from=uv /uv /uvx /usr/local/bin/

RUN set -eu; \
    for version in 24 26; do \
        rm -f "/opt/node-${version}/bin/docker-entrypoint.sh" \
            "/opt/node-${version}/bin/yarn" \
            "/opt/node-${version}/bin/yarnpkg"; \
        ln -sfn node "/opt/node-${version}/bin/nodejs"; \
    done; \
    ln -s /opt/mysql-client/bin/mysql /usr/local/bin/mysql; \
    ln -s /usr/bin/fdfind /usr/local/bin/fd

ENV JAVA_HOME=/opt/temurin-25 \
    MAVEN_HOME=/opt/maven \
    GRADLE_HOME=/opt/gradle \
    NODE_HOME=/opt/node-26 \
    PATH=/opt/maven/bin:/opt/gradle/bin:/opt/node-26/bin:/opt/temurin-25/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin

RUN set -eu; \
    python --version; \
    uv --version; \
    uvx --version; \
    node --version; \
    npm --version; \
    /opt/node-24/bin/node --version; \
    PATH="/opt/node-24/bin:$PATH" /opt/node-24/bin/npm --version; \
    java --version; \
    javac --version; \
    /opt/temurin-8/bin/java -version; \
    mvn --version; \
    gradle --version; \
    git lfs version; \
    git config --system --get filter.lfs.process; \
    ffmpeg -version; \
    ffprobe -version; \
    mysql --version; \
    test -x /opt/eclipse-mat/MemoryAnalyzer; \
    test -x /opt/eclipse-mat/ParseHeapDump.sh

COPY --link --from=tools /out/muxcat /out/barista /usr/local/bin/
RUN muxcat --version && barista --version
COPY --chmod=755 mat mat-parse dev-env-init transcribe /usr/local/bin/
RUN transcribe --help

ENV SANDBOX_GUIDE=/usr/local/share/sandbox/ENVIRONMENT.md
COPY --chmod=644 ENVIRONMENT.md ${SANDBOX_GUIDE}
RUN test -s "$SANDBOX_GUIDE"

WORKDIR /workspace
