# devenv-aio

在 [devenv-base](../devenv-base/README.md) 上增加 OpenCode 2 和个人工具。Python 库、两套 JDK 和 Node.js、文档处理、浏览器、录屏转写和权限限制均见基础镜像文档。工作目录仍为 `/workspace`。

| 命令 | 用途 |
| --- | --- |
| `opencode2` | OpenCode 2，免费模型及刷新命令见[扩展速查](../../devenv-aio/ENVIRONMENT.md) |
| `muxcat` | 网络排查 |
| `barista`、`dev-env-init` | 按需运行 `dev-env-init`，把 JDK 8、25 和 Node.js 24、26 注册到 barista。启动时不自动执行 |

`cat "$SANDBOX_GUIDE"` 会显示基础环境和扩展工具两部分。构建时先安装 OpenCode，再复制个人工具。手动运行 **Build image** 并选择 `devenv-aio`，即可刷新 npm 的 `@opencode/cli` 版本和两个个人工具的 GitHub Release。没有定时更新任务。

## OpenCode 在共享主机上的设置

共享 UID 的 inotify 实例耗尽时，`inotify_init1()` 可能返回 `EMFILE`。OpenCode 后台服务在订阅目录时可能卡住，即使端口已监听也无法响应。参见 [OpenCode #62687](https://github.com/anomalyco/opencode/issues/62687) 和 [#32930](https://github.com/anomalyco/opencode/pull/32930)。

- `OPENCODE_DISABLE_FILEWATCHER=1` 避免上述阻塞，代价是外部修改不会触发文件监听。环境变量由 CLI 和子进程继承，不需要修改宿主机限制。
- `OPENCODE_DISABLE_AUTOUPDATE=1` 让版本随镜像更新。`OPENCODE_DISABLE_MODELS_FETCH=1` 默认使用内置目录，无需预写用户缓存。模型实际推理仍需联网。手动刷新时用 `--standalone` 启动独立进程，避免复用已加载旧设置的服务。
- 免费模型可能限流、下架或受地区限制。更新速查前，用不含敏感数据的临时目录验证文件读写，核实输出并确认模型仍免费。无需在 CI 中调用外部模型。

## 构建与验证

从仓库根目录执行。以下命令使用能读取本地镜像的 Docker 构建器。使用独立构建器时，将 `BASE_IMAGE` 换成已发布的完整引用。

```sh
docker buildx build --load --platform linux/amd64 -t sandbox-devenv-base:local devenv-base
docker buildx build --load --platform linux/amd64 -t sandbox-devenv-aio:local \
  --build-arg BASE_IMAGE=sandbox-devenv-base:local \
  --build-arg TOOLS_CACHE_BUST="$(date +%s)" devenv-aio
docker run --rm --network none -w /tmp sandbox-devenv-aio:local sh -ec '
  grep -Fx "# 工作环境速查" "$SANDBOX_GUIDE"
  grep -Fx "## 扩展工具" "$SANDBOX_GUIDE"
  muxcat --version
  barista --version
  opencode2 --version
  timeout -k 5 60 opencode2 --standalone models
'
```

构建时只在原生架构断网验证后台服务，跨架构模拟只检查版本。请在 ARM64 主机补跑上面的离线命令。联网验证时可让已列出的免费模型修复一段故意打乱顺序的去重代码，再通过断言检查顺序和重复项。
