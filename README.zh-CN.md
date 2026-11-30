[English](README.md) | **简体中文** | [Español](README.es.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | [Português](README.pt-BR.md)

# nerfwatch

**你的模型变差了吗？** nerfwatch 按计划对任意 LLM API 运行一套固定的、自动评分的测试集，把每次结果作为公开历史保存在 git 中，并在下降具有统计显著性时通知你。

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![两个模拟模型的每日通过率；模型 B 在第 21 天下降并被标记。合成演示数据。](docs/demo-chart.svg)

*合成演示数据，并非对任何真实模型的测量。`nerfwatch demo` 针对两个模拟模型，用真实的测试集、评分器和统计方法运行了 30 个模拟日，并从第 21 天起让模型 B 变差。模型 A 保持平稳；模型 B 在第 21 天被标记，并从第 22 天起被确认。*

## 快速开始

需要 Python 3.10 或更高版本，无需安装任何依赖。演示可离线运行。

**Windows (PowerShell)**

```powershell
git clone https://github.com/vladtarrow/nerfwatch; cd nerfwatch
python -m nerfwatch demo
$env:OPENAI_API_KEY = "sk-..."; python -m nerfwatch run -m openai:gpt-4.1-mini; python -m nerfwatch report
```

**macOS / Linux**

```bash
git clone https://github.com/vladtarrow/nerfwatch && cd nerfwatch
python3 -m nerfwatch demo
OPENAI_API_KEY=sk-... python3 -m nerfwatch run -m openai:gpt-4.1-mini && python3 -m nerfwatch report
```

`run` 会打印调用次数、token 数和预估费用，并在花费任何费用之前先询问。`report` 会写出 `site/index.html` 并打印摘要。如果使用 [uv](https://docs.astral.sh/uv/)，可以跳过克隆：`uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`。

## 功能特性

- **固定的测试集，不用 LLM 评判。** 五个类别共 78 个确定性任务，每个都由代码评分：
  - 编码：20 个 Python 函数，由隐藏的单元测试检查，测试在带超时的独立进程中运行；
  - 数学：20 道有精确答案的题目（整数、分数）；
  - 指令遵循：18 个任务，检查 JSON schema、长度、行数和字数规则、禁用词、精确复制；
  - 长上下文：8 个检索任务，在生成的 2k 到 16k token 的日志中进行，包含干扰项、计数和两跳问题；
  - 工具调用：12 个任务，必须产生带有正确参数的正确原生工具调用，或在不需要调用时不产生调用。
- **任意模型，使用你自己的密钥。** 支持 OpenAI、Anthropic、Google Gemini、OpenRouter、DeepSeek、Ollama、llama.cpp 以及任何其他兼容 OpenAI 的服务器。密钥从环境变量读取，绝不会写入磁盘。
- **花钱之前先看费用。** 每次运行都会先显示调用次数、token 数和预估费用；首次运行之后，预估会使用你实测的 token 数。`--max-cost` 会在预估超出预算时拒绝启动，并在运行超出预算时停止。
- **git 中的公开历史。** 每次尝试对应 `results/` 中的一行 JSON。提交该文件夹后，历史就带有时间戳且可审计。
- **站得住脚的统计。** 每个每日分数都有 95% 区间，用精确的分层检验判断下降，对各类别做 Holm 校正，且只有在连续多日重复出现时才会确认下降。
- **不只是一个分数。** 仪表板还会跟踪每次回复的输出 token 中位数（模型开始减少思考时，最先会在这里体现）、API 报告的模型版本、OpenRouter 上的上游提供商、错误率以及你的请求设置的变更。
- **在 GitHub Actions 上每日运行。** 现成的工作流每天运行测试集、提交结果、把仪表板发布到 GitHub Pages，并在确认下降时失败，这样 GitHub 就会通知你。在你添加密钥之前，它保持关闭。
- **无依赖。** 仅使用 Python 标准库。CI 中测试了 Windows、macOS 和 Linux。

![nerfwatch report 在合成演示数据上的终端输出](docs/demo-report.svg)

## 每天监控一个模型

1. 为你的历史记录创建一个仓库，例如 `my-model-watch`，并把 [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml) 复制进去。也可以直接 fork 本仓库。
2. 在 **Settings > Secrets and variables > Actions** 中，把你的 API 密钥添加为 secrets（`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`、`GEMINI_API_KEY`、`OPENROUTER_API_KEY`、`DEEPSEEK_API_KEY`），并添加变量 `NERFWATCH_MODELS`，值为要监控的模型，以空格分隔，例如 `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`。可选变量：`NERFWATCH_REPEATS`（默认 3）和 `NERFWATCH_MAX_COST`（以美元计的每日预算，默认 5）。预算需要有价格才能生效：对于内置价格表中没有的模型，请设置 `NERFWATCH_PRICE_IN` 和 `NERFWATCH_PRICE_OUT`（每 100 万 token 的美元价格），或把 `NERFWATCH_MAX_COST` 设为 `none`。
3. 在 **Settings > Pages** 中，把来源设置为 **GitHub Actions**。
4. 在 **Actions** 标签页中手动启动一次，或等待每天 06:23 UTC 的定时运行。

当 `NERFWATCH_MODELS` 为空时，工作流会被跳过。如果想在没有密钥的情况下试用 Pages 设置，可以手动运行并勾选 **demo**：它会发布合成演示仪表板。

### 作为 GitHub Action 使用

nerfwatch 也可以作为 Action 用在你自己的工作流里。它会安装 nerfwatch、运行测试套件、在 `site/` 中生成仪表盘，并设置输出 `status`（`ok` 或 `drop`）、`drops`、`results` 和 `site`。API 密钥通过 inputs 从你的 secrets 传入，绝不会写入结果。全部 inputs 见 [`action.yml`](action.yml)。

```yaml
name: model check
on:
  schedule:
    - cron: "23 6 * * *"
  workflow_dispatch:
permissions:
  contents: write
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: vladtarrow/nerfwatch@v0.1.2
        with:
          models: openai:gpt-4.1-mini anthropic:claude-haiku-5-5
          openai-api-key: ${{ secrets.OPENAI_API_KEY }}
          anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
          max-cost: "2"
          fail-on-drop: "true"
      - name: Commit results
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add results
          git commit -m "results: $(date -u +%F)" && git push || true
```

请在多次运行之间保留 `results/`（像上面那样提交它），这样每次运行都会与历史记录比较。设置 `fail-on-drop: "true"` 后，确认下降时任务会失败，GitHub 会通知你。

## 命令

| 命令 | 作用 |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | 运行测试集，把结果追加到 `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | 给出一次运行的调用次数、token 数和费用，但不实际运行 |
| `nerfwatch report [--fail-on-drop]` | 生成 `site/`（HTML、`data.json`、SVG 图表和徽章）并检验是否下降 |
| `nerfwatch demo` | 在合成数据上离线端到端运行 |
| `nerfwatch suite list \| show TASK \| validate \| hash` | 检查并自检测试集 |
| `nerfwatch providers` | 列出提供商及其读取的环境变量 |

`run` 的常用选项：`--only coding,math`、`--skip coding`、`--task "math/*"`、`--concurrency 4`、`--effort high`、`--temperature 0`、`--max-tokens N`、`--label NAME`、`--extra-body '{"top_p": 0.9}'`（因提供商而异；Anthropic 当前的 API 会拒绝 `top_p`）、`--save-responses failed|all|none`。`report` 的常用选项：`--baseline first|rolling`、`--baseline-days 7`、`--window-days 1`、`--alpha 0.01`、`--min-drop 3`、`--confirm-days 2`。

模型以 `provider:model` 的形式命名：

| 提供商 | 示例 | 密钥 |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` 或 `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | 无（用 `OLLAMA_BASE_URL` 修改地址） |
| llama.cpp | `llamacpp:local` | 无（要使用工具调用，请用 `--jinja` 启动 `llama-server`） |
| 其他兼容 OpenAI 的服务 | `compat:my-model` | `NERFWATCH_BASE_URL`，可选 `NERFWATCH_API_KEY` |

## 工作原理

1. **冻结的测试集。** 测试集 `v1` 永不改变。测试会固定其 SHA-256 哈希，对提示词、工具或评分规则的任何修改都必须作为新版本发布，因此分数不会因为测试本身变了而变化。每个任务都带有一个必须通过的参考答案，以及必须失败的已知错误答案；`nerfwatch suite validate` 会检查所有这些答案。
2. **运行。** 每个任务运行 `--repeats` 次（默认 3 次），使用提供商的默认采样，因为许多当前的模型会拒绝 `temperature`。传入 `--temperature` 或 `--effort` 可以固定它们。API 错误和超时记为错误，而不是失败。
3. **评分。** 数学、指令、长上下文和工具调用由纯函数评分。代码答案在单独的 Python 进程中以隔离模式运行，位于临时文件夹，带有超时，并且其环境中没有你的 API 密钥。
4. **基线与窗口。** 默认情况下，数据的前 7 天作为基线，最近一天作为窗口（`--baseline rolling` 则改为与窗口之前的 7 天比较）。
5. **检验。** 只比较两者中都存在的任务。在每个任务内部，“没有变化”意味着每次尝试落入任一窗口的可能性相同，因此当前通过次数服从超几何分布；nerfwatch 把这些逐任务的分布卷积成总数的精确分布（即 Cochran-Mantel-Haenszel 检验的精确形式）。由此得到总体分数和每个类别的单侧 p 值，并在这六个之间做 Holm 校正。
6. **判定。** 当某个范围的校正后 p 值低于 0.01 且下降至少 3 个百分点时，该范围显著。单日显著为*可能下降*；在下一个不重叠的窗口（默认为下一个日历日）再次显著，则为*确认下降*；数据中出现空缺会使其重置。变化量的 95% 区间由分层自助法得出。

合成演示中的一行结果，省略了部分字段：

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## 与其他方案的比较

| | 它是什么 | nerfwatch 的不同之处 |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | 一个严谨的、预先注册的每日基准测试，针对通过订阅经由 Claude Code 提供的 Claude Opus 5.5（以及 Fable 5.2），带有校准过的私有问题集，基于 Inspect 构建。 | nerfwatch 是一个工具，你可以通过 API 把它指向任意模型和提供商，它带有包含编码、工具调用和长上下文的开放测试集，以及你自己的公开历史。如果你关心的是 Claude Code 中的 Opus，请看 livenerf。 |
| [Inspect](https://inspect.aisi.org.uk/)、[lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness)、[promptfoo](https://github.com/promptfoo/promptfoo) | 用于构建和运行评测的框架。 | nerfwatch 是一个现成的、固定的回归监控工具，内置调度、历史记录和下降统计。 |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | 一个面向 Codex 的 macOS 菜单栏应用，通过 Codex 自身的记录和随机数指纹来检查回答的是否是你选的模型。 | nerfwatch 衡量模型在一套任务上的表现，适用于任何提供商和操作系统；它不负责识别是哪个模型在回答。 |
| 公开排行榜和竞技场 | 某一时间点的模型排名。 | nerfwatch 跟踪的是一个端点随时间的变化，按你调用它的方式。 |

## 常见问题

**下降能证明提供商削弱了模型吗？** 不能。它只表明相同的任务现在通过得更少、有多大把握，以及问题出在哪里。可能的原因包括量化或路由变更、同名背后换了新快照、API 默认值变化（例如推理强度）、你自己的设置，或者服务中断。仪表板会显示 API 报告的模型版本和你的请求设置，因此部分原因是可以看出来的。

**有哪些数据会离开我的机器？** 只有发给你指定的提供商的请求。没有遥测，没有其他网络调用。密钥从环境变量读取，绝不会写入结果。

**运行模型编写的代码安全吗？** 编码任务会在你的机器上运行模型编写的代码：在单独的进程中、临时文件夹里、带超时，且环境中没有你的机密信息，但这并不是沙箱。请在 CI 或容器中运行，或使用 `--skip coding`。参见 [SECURITY.md](SECURITY.md)。

**一次运行要花多少钱？** 运行 `nerfwatch estimate -m ...`。使用默认的 3 次重复，会规划 234 次调用，约 216k 输入 token 和 47k 输出 token；按内置价格表，`openai:gpt-4.1-mini` 约为 $0.16，`anthropic:claude-opus-5-5` 约为 $1.79。这些只是估算：推理模型会使用更多输出 token，而且价格会变。

**它能发现多小的下降？** 在演示数据上，3 次重复时一天的分数有约 ±4 个百分点的 95% 区间。更小的下降需要更多重复次数或更长的窗口（`--window-days 3`）。

**测试集是公开的。模型会不会用它来训练？** 会。被记住的答案不会漂移，所以工具仍然能看到随时间的变化，但绝对分数不能当作排行榜。

**为什么健康的模型也可能出现可能下降？** 检验每天都在运行，所以 1% 的误报率仍会时不时触发。这就是为什么只有在连续多日重复出现时才会确认下降。

## 参与贡献

欢迎提交错误报告、新的提供商、评分器和更好的统计方法；参见 [CONTRIBUTING.md](CONTRIBUTING.md)。测试集的变更会作为新的测试集版本发布。用 `python -m unittest discover -s tests -t .` 运行测试。

## 许可证

[MIT](LICENSE)

## 致谢

- ninjahawk 的 [livenerf](https://github.com/ninjahawk/livenerf) 表明，人们非常需要发布当天的基线和一条诚实的每日序列。
- Evan Miller，[Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640)（2024），他主张把评测分数当作带不确定性的测量值。
- Wilson 得分区间、Cochran-Mantel-Haenszel 检验和 Holm 逐步下降法都是标准的统计方法；nerfwatch 用纯 Python 实现了它们。
- 有两个编码任务遵循公开规范：[RFC 6901](https://www.rfc-editor.org/rfc/rfc6901)（JSON Pointer）和 [Semantic Versioning 2.0.0](https://semver.org/)。
