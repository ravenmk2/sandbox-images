# node

用于只需要 Node.js 的沙箱任务，例如运行 JavaScript、安装项目依赖或复现 npm 问题。默认发布名为 `sandbox-node`。

## 设计与清单

[Dockerfile](../../node/Dockerfile) 直接继承官方 [node:26-slim](https://hub.docker.com/_/node)。提供 Node.js 26 和 npm，继承上游的入口、默认命令、用户和工作目录。主版本固定，补丁版本和系统包随上游标签及重新构建更新。

仓库不额外安装 npm 全局包、编译工具链、浏览器或其他语言运行时。项目有锁文件时，在项目目录使用 `npm ci`。需要 Chromium、OCR 或多语言开发工具时，选用 [dev-env-aio](../dev-env-aio/README.md)。

在任意目录运行 `cat "$SANDBOX_GUIDE"` 查看[镜像内速查说明](../../node/ENVIRONMENT.md)。

## 构建与验证

从仓库根目录执行，CI 同时发布 Linux AMD64 和 ARM64。

```sh
docker build --pull -t sandbox-node:local node
docker run --rm sandbox-node:local node --version
docker run --rm sandbox-node:local npm --version
```
