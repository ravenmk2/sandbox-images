# 工作环境速查

先用 `pwd` 确认当前目录，项目和输出路径以任务为准。

## 常用入口

- Debian 13，无需运行初始化脚本。Python 3.14 全局环境可直接用 `python`、`pip3`、`uv`。新建 venv 默认不继承预装库。
- Node 26、npm、JDK 25、Maven、Gradle。另有 `/opt/node-24`、`/opt/temurin-8`、`mat-parse`。
- 检索和排查用 rg、fd、jq、yq v4、git-lfs、muxcat、mysql、redis-cli、dig、nc、socat、strace、tcpdump。

## 文档与数据

- 读 Office 和文字 PDF 用 `markitdown input.docx > output.md`。PDF 也可用 `pdftotext input.pdf -`。
- 离线 MinerU 用 `mineru-kit parse input.pdf -o output.md`，默认 Flash 文本模式。独立解释器 `mineru-python`，API 用 `from mineru.parser import parse` 和 `parse(path, tier="flash", ocr_mode="txt").markdown()`。无 Basic 模型。
- Word 用 docx，PPT 用 pptx，Excel 用 openpyxl、xlsxwriter、xlrd（读 xls）。另有 pandas、NumPy、Matplotlib、Pillow、requests、bs4、lxml、yaml、PyMySQL、redis、Pandoc。
- 中文排版可用小米 MiSans 字体（`MiSans`、`MiSans VF`）。中日韩用 `Noto Sans CJK SC` 或 `Noto Serif CJK SC`，按语言替换后缀为 TC、HK、JP、KR。用 `fc-match "MiSans"` 查字体文件。

## 媒体与浏览器

- 录屏转文字用 `transcribe input.mp4 -l zh`，省略语言自动识别。本地多语言 small 模型在 `$WHISPER_MODEL_DIR`。可用 ffmpeg、ffprobe、cv2、zxingcpp。
- 扫描件先用 `pdftoppm -png -r 200 input.pdf page`，再用 `tesseract page-1.png stdout -l chi_sim+eng` 处理对应页，也可用 pytesseract。
- 已装 Chromium。用 `from playwright.sync_api import sync_playwright` 和 `p.chromium.launch()`，无需下载浏览器。

## 容器与权限

可用工具包括 Compose、Buildx、Skopeo 和 `kubectl`。本地未预装容器引擎。访问远端服务和集群、抓包及跟踪进程需要相应权限。
