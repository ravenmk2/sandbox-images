# Sandbox Images

## 镜像文档

| 镜像 | 适用场景 |
| --- | --- |
| [dev-env-aio](docs/dev-env-aio/README.md) | OpenSandbox 中的多语言开发、录屏转录、网页复现和容器排查 |
| [node](docs/node/README.md) | 只需 Node.js 26 和 npm 的任务 |
| [python](docs/python/README.md) | 只需 Python 3.15 和 pip 的任务 |

新增或维护镜像时，请参阅[镜像公共规范](docs/README.md)，了解目录结构、工作环境速查、构建缓存和发布前验证要求。

## 让助手快速了解环境

三个镜像均提供 `SANDBOX_GUIDE=/usr/local/share/sandbox/ENVIRONMENT.md`。可在 OpenSandbox 的助手启动提示中加入以下一句。

> 开始任务时先执行 `cat "$SANDBOX_GUIDE"` 了解预装工具和使用限制。若环境变量被覆盖，读取 `/usr/local/share/sandbox/ENVIRONMENT.md`。用 `pwd` 确认当前目录。

## 构建范围

- [批量构建](.github/workflows/build-all.yml) 只识别含 `Dockerfile` 的一级目录，保留 `docs/` 作为文档目录。仅改动 `docs/**` 或根 `README.md` 时跳过推送构建。改动镜像内的 `ENVIRONMENT.md` 时重建对应镜像。
- 手动运行批量构建会构建全部镜像。只需发布一个镜像及自定义标签时，使用[单镜像构建](.github/workflows/build-image.yml)。

## GHCR cleanup

[Cleanup images](.github/workflows/cleanup-images.yml) runs every Sunday at
04:17 Asia/Shanghai on the default branch. It manages only `sandbox-dev-env-aio`,
`sandbox-node` and `sandbox-python`. The repository needs Admin access to each
package under **Package settings → Manage Actions access**.

The workflow keeps tagged versions, versions updated in the last seven days
and all manifests they reference. Give historical images a tag if you rely on
them by digest. The registry cannot see references in external deployments.

To preview, select **Actions → Cleanup images → Run workflow** on the default
branch and leave `dry_run` checked. The job summary lists candidates and the
logs explain which versions were kept. Uncheck `dry_run` to delete candidates
manually. Scheduled runs delete automatically.

Run the offline tests with `python3 -B -m unittest discover -s .github/scripts`
using Python 3.11 or later.
