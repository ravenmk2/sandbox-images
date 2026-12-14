# 镜像公共规范

新增或维护镜像时，按本文组织构建文件、编写环境速查并验证交付结果。各镜像的用途、版本选择和工具清单见 [dev-env-aio](dev-env-aio/README.md)、[node](node/README.md) 和 [python](python/README.md)。

## 目录与职责

每个镜像使用一个仓库一级目录 `<image>/`，该目录同时是构建上下文。`docs/` 是保留的文档目录。镜像目录名以小写字母或数字开头，建议用短横线分隔单词，如 `dev-env-aio`。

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

在 Dockerfile 靠后的位置设置统一入口。文件应允许普通用户读取，无需执行初始化脚本或加载 shell 配置。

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

| 操作 | 当前工作流行为 |
| --- | --- |
| 仅修改 `docs/**` 或根 `README.md` | 跳过推送构建 |
| 修改镜像目录中的文件，包括 `ENVIRONMENT.md` | 通常只构建受影响的镜像 |
| 修改根 `.dockerignore`、[批量构建工作流](../.github/workflows/build-all.yml)，或无法取得对比基准 | 构建全部镜像 |
| 手动批量构建 | 构建全部镜像，发布 `latest` |
| 手动[单镜像构建](../.github/workflows/build-image.yml) | 同时发布自定义标签和 `latest` |

默认发布地址为 `ghcr.io/<owner>/sandbox-<image>`。新增镜像时更新[根目录索引](../README.md)，并检查是否需要加入 [GHCR 清理工作流](../.github/workflows/cleanup-images.yml)。批量构建会自动发现新的一级 Dockerfile，清理工作流使用独立的固定清单。
