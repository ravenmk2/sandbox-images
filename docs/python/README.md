# python

用于运行 Python 3.15 脚本、验证新版本兼容性或自行管理依赖的项目。默认发布名为 `sandbox-python`。

## 设计与清单

[Dockerfile](../../python/Dockerfile) 直接继承官方 [python:3.15-slim](https://hub.docker.com/_/python)。包含 Python 3.15、标准库和 pip，可直接调用 `python`、`python3`、`pip` 和 `pip3`。保留上游默认命令、用户和工作目录，补丁版本和系统包随上游标签及重新构建更新。

仓库不额外安装第三方 Python 库、编译工具链或模型。项目依赖可用 `python -m pip install -r requirements.txt` 安装。部分原生扩展在新版本 Python 上可能缺少预编译包。需要预装数据分析、OCR、语音识别或 Playwright 时，选用 [dev-env-aio](../dev-env-aio/README.md) 的 Python 3.14 环境。

在任意目录运行 `cat "$SANDBOX_GUIDE"` 查看[镜像内速查说明](../../python/ENVIRONMENT.md)。

## 构建与验证

从仓库根目录执行，CI 同时发布 Linux AMD64 和 ARM64。

```sh
docker build --pull -t sandbox-python:local python
docker run --rm sandbox-python:local python --version
docker run --rm sandbox-python:local python3 -m pip --version
docker run --rm sandbox-python:local pip3 --version
```
