# 镜像公共规范

新增或维护镜像时，按本文组织构建文件、编写环境速查并验证交付结果。各镜像的用途、版本选择和工具清单见 [devenv-base](devenv-base/README.md)、[devenv-aio](devenv-aio/README.md)、[node](node/README.md) 和 [python](python/README.md)。

## 目录与职责

每个镜像使用一个仓库一级目录 `<image>/`，该目录同时是构建上下文。`docs/` 是保留的文档目录。镜像目录名以小写字母或数字开头，建议用短横线分隔单词，如 `devenv-aio`。

| 路径 | 内容 | 随镜像发布 |
| --- | --- | --- |
| `<image>/Dockerfile` | 基础环境、依赖安装、运行入口及构建检查 | 按构建指令生成产物 |
| `<image>/ENVIRONMENT.md` | 给运行中的 AI 助手看的工作环境速查 | 是 |
| `docs/<image>/README.md` | 用途、设计取舍、工具清单、限制和验证命令，可按主题拆分 | 否 |
| `README.md` | 镜像索引、构建入口和维护说明 | 否 |

将依赖清单、校验文件和脚本放在对应构建上下文中。修改工具、版本或使用方式时，同步更新速查和维护文档。

## 工作环境速查

所有镜像采用同一标题和开头，便于助手从任意工作目录开始任务。

```markdown
# 工作环境速查

先用 `pwd` 确认当前目录，项目和输出路径以任务为准。
```

- 用简短中文列出默认运行时、常用命令、可直接导入的库及必要限制。存在多个版本或隔离环境时，写明默认版本和调用入口。
- 区分可直接离线使用的功能与需要网络、凭据或额外权限的操作。不要假定当前目录是 `/workspace`。
- 速查中不写 OpenSandbox、Docker、具体镜像名称或“本镜像”等表述。部署背景、构建细节和选型理由放在维护文档中。

派生镜像可在继承的速查末尾追加自己的 `ENVIRONMENT.md`，此时只写新增章节。独立镜像和基础镜像在 Dockerfile 靠后的位置设置统一入口。文件应允许普通用户读取，无需执行初始化脚本或加载 shell 配置。

```dockerfile
ENV SANDBOX_GUIDE=/usr/local/share/sandbox/ENVIRONMENT.md
COPY --chmod=644 ENVIRONMENT.md ${SANDBOX_GUIDE}
```

助手通过 `cat "$SANDBOX_GUIDE"` 读取。环境变量被覆盖时可直接读取上述绝对路径。

## 构建与缓存

- **优先复用构建缓存。** 将体积大、变化少的依赖放在靠前的层或独立阶段。只在安装前复制所需清单，最后合并经常变化的工具、脚本和速查文件。仅修改速查时，应能复用依赖安装层。
- GitHub Actions 按镜像目录隔离构建缓存。跨构建复用优先依靠镜像层，避免依赖缓存挂载中的文件。需要主动刷新版本时，将变化参数限定在相关阶段。
- 以 Linux AMD64 为优先验证平台，保留 ARM64 构建。按目标架构选择二进制文件，字体、模型等无架构差异的资源可共享下载阶段。
- 直接下载的工具和资源优先使用官方来源，记录版本和校验值，保留必要的许可说明。预装模型前核对所需文件的总大小，超过 512 MB 先确认再下载。

## 验证与发布

从仓库根目录执行以下命令。将 `image` 设为目标目录名，在断网且工作目录为 `/tmp` 的环境中验证速查入口。

```sh
image=node
docker buildx build --load --platform linux/amd64 -t "sandbox-$image:local" "$image"
docker run --rm --network none -w /tmp "sandbox-$image:local" sh -ec '
  test "$SANDBOX_GUIDE" = /usr/local/share/sandbox/ENVIRONMENT.md
  test -r "$SANDBOX_GUIDE"
  grep -Fx "# 工作环境速查" "$SANDBOX_GUIDE"
'
```

再按对应维护文档验证关键命令和实际输入输出。标为离线可用的功能要在断网条件下验证，避免遗漏首次运行才下载的依赖。

## 构建清单与发布

在 [images.yaml](../images.yaml) 注册一级目录。独立镜像填写 `{}`，派生镜像填写 `{base: devenv-base}`，并在首个 `FROM` 前声明 `ARG BASE_IMAGE`，在运行阶段使用 `FROM ${BASE_IMAGE}`。目前支持两级依赖。未注册目录不参与构建和清理。

| 操作 | 构建范围 |
| --- | --- |
| 仅修改 `docs/**` 或根 `README.md` | 跳过推送构建 |
| 修改镜像目录中的文件，包括 `ENVIRONMENT.md` | 对应镜像及其派生镜像 |
| 修改 `images.yaml`、根 `.dockerignore`、`images.py`、`build-all.yml`、`build-publish.yml`，或无法取得对比基准 | 全部镜像 |
| 手动[批量构建](../.github/workflows/build-all.yml) | 全部镜像，发布 `latest` |
| 手动[单镜像构建](../.github/workflows/build-image.yml) | 仅所选镜像，发布 `latest` 和可选的自定义 `tag` |

[构建脚本](../.github/scripts/images.py) 将独立、基础和派生镜像分组。独立和基础组并行。派生组等待整个基础组成功，同次构建使用对应的多架构 digest。没有重建基础镜像时，使用同前缀的 `latest` 或手动指定的 `base_tag`。新前缀首次发布请先批量构建。

[发布工作流](../.github/workflows/build-publish.yml) 默认推送到 `ghcr.io/<owner>/sandbox-<image>`。新增镜像时更新[根目录索引](../README.md)，并为仓库配置包的管理权限。[清理工作流](../.github/workflows/cleanup-images.yml) 只管理清单中默认前缀的包。移出清单会停止后续清理，不会删除已发布的包。
