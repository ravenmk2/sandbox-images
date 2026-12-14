# dev-env-aio

面向 OpenSandbox 的 Docker 后端，供 AI 助手在临时工作区内开发、复现网页问题、分析录屏和生成报告。默认发布名为 `sandbox-dev-env-aio`。以 Linux AMD64 为主要验证平台，同时保留 ARM64 构建。

镜像基于 Debian 13 和 Python 3.14，工作目录为 `/workspace`。继承上游默认用户 root，运行平台可以覆盖用户和启动命令。镜像不会自行启动服务，也不会自动调用 `dev-env-init`。

## 常用操作

在任意工作目录执行 `cat "$SANDBOX_GUIDE"` 可读取[镜像内速查说明](../../dev-env-aio/ENVIRONMENT.md)。文件固定放在 `/usr/local/share/sandbox/ENVIRONMENT.md`，挂载项目或改变工作目录不会影响读取。若要助手启动时主动读取，可采用[仓库说明中的提示](../../README.md#让助手快速了解环境)。

### Office 读写与离线文档提取

| 任务 | Python 接口 |
| --- | --- |
| 读写 Word 文档 | `from docx import Document`，支持 DOCX |
| 读写 PowerPoint 演示文稿 | `from pptx import Presentation`，支持 PPTX |
| 读写 Excel 工作簿 | openpyxl 读写 XLSX，XlsxWriter 创建 XLSX，xlrd 读取旧版 XLS |
| 提取 Markdown | `from markitdown import MarkItDown`，调用 `MarkItDown().convert_local("input.docx").text_content` |

```sh
markitdown input.docx > output.md
mineru-kit parse input.pdf -o output.md
mineru-python -c 'from mineru.parser import parse; print(parse("input.pdf", tier="flash", ocr_mode="txt").markdown())'
```

[MarkItDown](https://github.com/microsoft/markitdown) 安装了 Word、Excel、PowerPoint 和 PDF 对应的本地转换依赖。未配置云端文档服务或图片描述服务。

MinerU 4.4.6 的依赖提供了同名的 `pptx` 和 `magika` 模块，因此安装在独立环境 `/opt/mineru` 中。用 `mineru-python` 调用其 Python API，普通 `python` 保留给 Office 库和 MarkItDown。无需手动激活环境。

- 需要离线处理带文本层的 PDF 时，优先用 `mineru-kit parse`。镜像入口默认传入 `--tier flash --ocr-mode txt`。原生 Python API 需显式指定这两个参数。显式指定其他档位或远程请求时走上游参数。
- `mineru parse` 是带文档库的另一套命令，默认指定 Flash，但其自动识别可能触发 OCR。镜像设置 `MINERU_MODEL_SOURCE=local` 并关闭遥测，未下载 Basic 或 VLM 模型。缺少权重时本地解析会报错，详见 [MinerU 本地模型配置](https://opendatalab.github.io/MinerU/usage/model_source/)。
- Flash 文本模式无法从纯扫描页提取文字。用 `pdftoppm -png -r 200 input.pdf page` 渲染页面，再用 `tesseract` 识别。表格、公式和阅读顺序需要复核。

### 转录视频和音频

```sh
transcribe meeting.mp4 -l zh > meeting.txt
transcribe interview.wav
```

输出包含每段文字的起止秒数。省略语言时自动检测。命令使用 CPU INT8 和语音活动检测，直接读取本地文件，无需 GPU、联网或首次下载。需要定制转录参数时，使用同一模型的本地目录。

```python
import os
from faster_whisper import WhisperModel

model = WhisperModel(os.environ["WHISPER_MODEL_DIR"], device="cpu",
                     compute_type="int8", local_files_only=True)
segments, info = model.transcribe("meeting.mp4", language="zh")
for segment in segments:
    print(segment.start, segment.end, segment.text)
```

`WHISPER_MODEL_DIR` 默认为 `/opt/models/faster-whisper-small`。直接传入模型名 `"small"` 会走 Hugging Face 缓存查找和下载逻辑，离线脚本请传本地路径。

### 截图、OCR 和报告

使用 Python 同步 API，让截图、图像处理和表格输出共用一个解释器。Playwright 及配套 Chromium 已安装在镜像内，浏览器目录为 `/opt/ms-playwright`。无需 npm 项目，也无需运行浏览器安装命令。

```sh
python - <<'PY'
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.set_content("<h1>中文截图测试</h1>")
    page.screenshot(path="page.png", full_page=True)
    browser.close()
PY
tesseract page.png stdout -l chi_sim+eng --psm 6
pdftotext report.pdf -
```

`python`、`python3`、`pip` 和 `pip3` 默认使用同一套全局环境。临时补包可用 `python -m pip install 包名`，需要对安装目录有写权限。项目创建独立虚拟环境后，默认不会继承镜像的全局库。

### 中日韩字体

本镜像使用小米 MiSans 字体。常规体、粗体和可变字体取自[小米官方字体包](https://hyperos.mi.com/font/download)，保留原始字体文件，许可协议位于 `/usr/local/share/doc/misans/LICENSE.pdf`。使用时请遵守[小米的嵌入及分发条款](https://hyperos.mi.com/font/faq)，请勿单独分发字体。

| 用途 | 字体族或文件 |
| --- | --- |
| Office、浏览器、图表 | `MiSans`，常规和粗体文件在 `/usr/local/share/fonts/misans/` |
| 需要连续调节字重的应用 | `MiSans VF`，文件为 `MiSansVF.ttf`，字重范围 150–700 |
| 中日韩无衬线、衬线和等宽 | `Noto Sans CJK SC`、`Noto Serif CJK SC`、`Noto Sans Mono CJK SC`，后缀 SC、TC、HK、JP、KR 分别对应简中、繁中、香港、日文、韩文 |

没有额外覆盖系统默认字体。需要固定排版时显式指定字体族。例如在网页中使用 `font-family: "MiSans", "Noto Sans CJK SC", sans-serif`。设置 Office 文档字体时，接收方也需要有对应字体才能保持相同排版。

```sh
fc-match -f '%{file}\n' 'MiSans:style=Bold'
fc-list :lang=zh-cn family
fc-match 'Noto Sans CJK JP'
```

MiSans 在独立构建阶段下载，两个架构共享同一份产物。官方包或许可协议更新后，复核文件内容、解压路径及 SHA-256，再更新 Dockerfile。Noto CJK 由 [Debian 字体包](https://packages.debian.org/trixie/fonts-noto-cjk) 提供。

## 工具清单

| 类别 | 预装内容 |
| --- | --- |
| 运行时 | Python 3.14、pip、uv、uvx、Node.js 26（默认）和 24、npm、Temurin JDK 25（默认）和 8 |
| 构建与 Java 分析 | build-essential、binutils、pkg-config、Maven 3.10.2、Gradle 9.9.3、Eclipse MAT 1.17.0、`mat`、`mat-parse` |
| 开发和文件操作 | Git、Git LFS、SSH 客户端、bash-completion、Vim、less、ripgrep、fd、fzf、tree、jq、Mike Farah yq v4、file、zip、unzip、xz、curl、wget |
| 音视频与 OCR | FFmpeg、ffprobe、faster-whisper、PyAV、Tesseract 简中和英语、pytesseract、NumPy、OpenCV headless、zxing-cpp |
| 字体 | MiSans、MiSans VF、Noto CJK、文泉驿正黑、Liberation、Noto Color Emoji、Fontconfig |
| 脚本与报告 | requests、Pillow、PyYAML、pandas、openpyxl、lxml、Beautiful Soup、cryptography、Matplotlib、Pandoc、Poppler 工具 |
| 文档 | MarkItDown、MinerU Flash、python-docx、python-pptx、XlsxWriter、xlrd |
| 数据库 | MySQL 8.4 客户端、redis-tools、PyMySQL、redis Python 客户端 |
| 系统与网络排查 | htop、procps、iproute2、dig、host、netcat、socat、strace、tcpdump、muxcat |
| 浏览器 | Python Playwright、匹配版本的 Chromium 和 Headless Shell |
| 容器与集群 | Docker CLI、Compose v2、Buildx、Skopeo、kubectl（含 Kustomize） |

运行 `dev-env-init` 可将两套 JDK 和 Node.js 注册到 barista。默认 PATH 已指向 JDK 25 和 Node.js 26。MAT 图形界面需要显示服务，无桌面环境优先用 `mat-parse`。

## OpenSandbox 权限边界

| 操作 | 必要条件 |
| --- | --- |
| `docker compose config`、`kubectl kustomize ./overlays/dev` | 只需可读的本地配置及相关文件 |
| `skopeo inspect docker://docker.io/library/alpine:latest` | 能访问镜像仓库，私有仓库还需要相应凭据 |
| `docker ps`、`docker compose up`、`docker buildx build` | 平台授权的 Docker 服务或相应的远程构建器 |
| `kubectl get pods` | 可访问的 API Server、有效 kubeconfig 和对应 RBAC 权限 |
| `tcpdump`、`strace` | 受 Linux capabilities、进程归属、seccomp 和平台策略限制 |

镜像只带 Docker 客户端和插件，不含 `dockerd`、Podman、集群凭据或宿主机 socket。不要将宿主机 Docker socket 直接暴露给运行不受信任代码的沙箱。需要执行镜像构建时，优先使用单独授权的远程构建服务。kubectl 版本应与目标 API Server [相差至多一个次版本](https://kubernetes.io/releases/version-skew-policy/#kubectl)。

**Rootless Podman 评估。** 普通 Linux 用户可以使用 rootless Podman。嵌套在 Docker 沙箱内还取决于能否创建用户命名空间、使用从属 UID/GID 映射、访问合适的存储和网络后端。标准多用户映射通常涉及 `/etc/subuid`、`/etc/subgid`、`newuidmap` 和 `newgidmap`。OpenSandbox Docker 配置默认启用 `no_new_privileges` 并沿用 Docker 的 seccomp 策略，这些条件在低权限沙箱中通常无法同时满足。本镜像保留平台隔离设置。实际能力以部署配置和运行测试为准。

参考 [OpenSandbox Docker 配置](https://github.com/opensandbox-group/OpenSandbox/blob/main/server/configuration.md)、[Podman rootless 教程](https://github.com/podman-container-tools/podman/blob/main/docs/tutorials/rootless_tutorial.md) 和 [Docker seccomp 文档](https://docs.docker.com/engine/security/seccomp/)。

以 root 启动 Chromium 时浏览器自身的沙箱会关闭。处理不受信任的页面时，应评估独立用户和平台隔离策略，参见 [Playwright 容器指南](https://playwright.dev/python/docs/docker)。

## 构建与维护

从仓库根目录构建，在断网容器里复查 Python、浏览器和本地模型。

```sh
docker buildx build --load --platform linux/amd64 -t sandbox-dev-env-aio:local dev-env-aio
docker run --rm --network none -i sandbox-dev-env-aio:local python - < dev-env-aio/smoke.py
docker run --rm --network none -i sandbox-dev-env-aio:local python - < dev-env-aio/smoke-docs.py
docker run --rm --network none -w /tmp sandbox-dev-env-aio:local sh -c 'cat "$SANDBOX_GUIDE"'
docker run --rm --network none sandbox-dev-env-aio:local pip3 check
```

- [Dockerfile](../../dev-env-aio/Dockerfile) 将 APT、Python 库、浏览器、模型和工具下载分开缓存。跨架构共享模型层，按目标架构选择二进制。优先使用 `COPY --link` 合并独立产物。仅在 `tools` 阶段使用每次 CI 都变化的 `TOOLS_CACHE_BUST`，最后复制本地脚本。GitHub Actions 的 [BuildKit 缓存挂载](https://docs.docker.com/build/ci/github-actions/cache/) 默认不跨运行保留。
- [Python 依赖](../../dev-env-aio/requirements.txt) 通过 uv 安装到临时前缀再合并到 `/usr/local`。3.14 能覆盖当前语音依赖的双架构预编译包。升级时检查 PyAV 的文件解码接口，单独验证 `import` 无法发现这类问题。Playwright 和 MinerU 分别在独立阶段固定版本。MinerU 依赖中只允许 jieba 从源码构建。[文档测试](../../dev-env-aio/smoke-docs.py) 会读写三种 Office 文件并检查 Markdown 内容，在原生架构额外验证空模型目录下的 PDF 解析。
- [多语言 small 模型](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) 的四个运行文件共 486,212,372 字节。升级时在下载前核对总量，超过 512 MB 先征得确认。同步更新固定提交和 [SHA-256 清单](../../dev-env-aio/whisper.sha256)。kubectl 和 yq 的版本与两个架构的校验值也要一起更新。
- 构建时先断网执行 [冒烟测试](../../dev-env-aio/smoke.py)，验证依赖、客户端和 OCR 语言包。原生架构额外启动 Chromium、解码 WAV 并运行模型。跨架构模拟构建跳过浏览器启动和推理，应在目标主机上补跑上面的离线验证。安装软件和下载模型的阶段需要联网。
