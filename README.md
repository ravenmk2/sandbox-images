# Sandbox Images

## 镜像文档

| 镜像 | 适用场景 |
| --- | --- |
| [devenv-base](docs/devenv-base/README.md) | 多语言开发、录屏转录、文档处理、网页复现和容器排查 |
| [devenv-aio](docs/devenv-aio/README.md) | 在 devenv-base 上增加 OpenCode 2、muxcat、barista 和 dev-env-init |
| [node](docs/node/README.md) | 只需 Node.js 26 和 npm 的任务 |
| [python](docs/python/README.md) | 只需 Python 3.15 和 pip 的任务 |

新增或维护镜像时，请参阅[镜像公共规范](docs/README.md)，了解目录结构、工作环境速查、构建缓存和发布前验证要求。

## 让助手快速了解环境

所有镜像均提供 `SANDBOX_GUIDE=/usr/local/share/sandbox/ENVIRONMENT.md`。可在 OpenSandbox 的助手启动提示中加入以下一句。

> 开始任务时先执行 `cat "$SANDBOX_GUIDE"` 了解预装工具和使用限制。若环境变量被覆盖，读取 `/usr/local/share/sandbox/ENVIRONMENT.md`。用 `pwd` 确认当前目录。

## 构建范围

[images.yaml](images.yaml) 列出参与构建和清理的镜像。推送清单变更会触发全量构建。使用新前缀时，手动运行 [Build all images](.github/workflows/build-all.yml)，先发布基础镜像，再按其 digest 构建派生镜像。

- 同一镜像前缀的推送构建、手动批量构建和手动单镜像构建共用一个队列。前一次工作流结束后，下一次才会启动。同一次批量构建中的独立镜像仍可并行发布。
- 推送时按目录变更构建。修改 `devenv-base/` 会同时更新 `devenv-aio`，只改 `devenv-aio/` 则直接使用已发布的 base。仅改 `docs/**` 或根 `README.md` 不触发构建。
- 个人工具发布后，手动运行 [Build image](.github/workflows/build-image.yml)，填 `directory=devenv-aio` 即可更新 `latest`。`tag` 可选，`base_tag` 默认 `latest`。手动单镜像构建不会连带发布其他镜像。

## GHCR cleanup

[Cleanup images](.github/workflows/cleanup-images.yml) runs every Sunday at
04:17 Asia/Shanghai on the default branch. It manages the `sandbox-` packages registered in [images.yaml](images.yaml). The repository needs Admin access to each
package under **Package settings → Manage Actions access**.

The workflow keeps tagged versions, versions updated in the last seven days
and all manifests they reference. Give historical images a tag if you rely on
them by digest. The registry cannot see references in external deployments.

To preview, select **Actions → Cleanup images → Run workflow** on the default
branch and leave `dry_run` checked. The job summary lists candidates and the
logs explain which versions were kept. Uncheck `dry_run` to delete candidates
manually. Scheduled runs delete automatically.

Run the offline tests with `python3 -B -m unittest discover -s .github/scripts`
using Python 3.11 or later and `PyYAML==6.0.3`.
