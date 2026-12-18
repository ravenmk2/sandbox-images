## 扩展工具

- 可用 `muxcat`。需要用 `barista` 管理多版本时，运行 `dev-env-init` 注册预装的两套 JDK 和 Node.js。
- `opencode2` 默认关闭文件监听、自动升级和模型目录自动拉取。模型推理需要联网。只向外部模型发送允许共享的内容。

### OpenCode 免费模型

按以下顺序直接指定模型，无需先刷新清单。可用性随时间和地区变化。2026-12-18 测试时，除 HY4 Flash 因免费额度耗尽未能完成验证外，其余三款均通过了 Python 文件编辑测试。

1. `opencode/deepseek-v4.1-flash-free`
2. `opencode/hy4-flash-free`
3. `opencode/mimo-v2.6-flash-free`
4. `opencode/nemotron-3.5-lightning-free`

例如 `opencode2 run -m opencode/deepseek-v4.1-flash-free '检查当前目录的测试'`。遇到限流、免费额度耗尽、下架或地区限制时，直接切换到下一款模型。仅当上述模型均不可用时，运行以下命令重新获取候选，确认仍免费后再使用。不要自动切换到付费模型。

```sh
env -u OPENCODE_DISABLE_MODELS_FETCH opencode2 --standalone models | grep -E '^opencode/.+-free$'
```
