**English** | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | [Português](README.pt-BR.md)

# nerfwatch

**Did your model get worse?** nerfwatch runs a fixed, auto-graded test suite against any LLM API on a schedule, keeps every result in git as public history, and tells you when a drop is statistically significant.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Daily pass rate of two mock models; model B drops on day 21 and is flagged. Synthetic demo data.](docs/demo-chart.svg)

*Synthetic demo data, not a measurement of any real model. `nerfwatch demo` ran the real suite, graders and statistics against two mock models for 30 simulated days and made model B worse from day 21. Model A stays flat; model B is flagged on day 21 and confirmed from day 22.*

## Quick start

Python 3.10 or newer, nothing to install. The demo runs offline.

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

`run` prints the number of calls, tokens and the estimated cost, and asks before it spends anything. `report` writes `site/index.html` and prints a summary. With [uv](https://docs.astral.sh/uv/) you can skip the clone: `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Features

- **A fixed suite, no LLM judge.** 78 deterministic tasks in five categories, each graded by code:
  - coding: 20 Python functions checked by hidden unit tests that run in a separate process with a timeout;
  - math: 20 problems with exact answers (integers, fractions);
  - instruction following: 18 tasks checked for JSON schema, length, line and word rules, forbidden words, exact copies;
  - long context: 8 retrieval tasks in generated logs of 2k to 16k tokens, with distractors, counting and two-hop questions;
  - tool calls: 12 tasks that must produce the right native tool call with the right arguments, or no call when none is needed.
- **Any model, your own key.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp and any other OpenAI-compatible server. Keys come from environment variables and are never written to disk.
- **Cost before you spend.** Every run starts with calls, tokens and an estimated cost; after the first run the estimate uses your measured token counts. `--max-cost` refuses to start above a budget and stops a run that goes over.
- **Public history in git.** Each attempt is one JSON line in `results/`. Commit the folder and the history is timestamped and auditable.
- **Statistics that hold up.** 95% intervals on every daily score, an exact stratified test for drops, Holm correction across categories, and a drop is only confirmed when it repeats on consecutive days.
- **More than a score.** The dashboard also tracks median output tokens per reply (a model that starts thinking less often shows up here first), the model version the API reports, the upstream provider on OpenRouter, error rates and changes to your request settings.
- **Daily runs on GitHub Actions.** A ready workflow runs the suite every day, commits the results, publishes the dashboard to GitHub Pages and fails when a drop is confirmed, so GitHub notifies you. It stays off until you add keys.
- **No dependencies.** Standard-library Python only. Windows, macOS and Linux are tested in CI.

![Terminal output of nerfwatch report on the synthetic demo data](docs/demo-report.svg)

## Watch a model every day

1. Create a repository for your history, for example `my-model-watch`, and copy [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml) into it. A fork of this repository works too.
2. In **Settings > Secrets and variables > Actions**, add your API keys as secrets (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) and a variable `NERFWATCH_MODELS` with the models to watch, separated by spaces, for example `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Optional variables: `NERFWATCH_REPEATS` (default 3) and `NERFWATCH_MAX_COST` in USD per day (default 5). A budget needs a price: for a model missing from the built-in price table, set `NERFWATCH_PRICE_IN` and `NERFWATCH_PRICE_OUT` (USD per 1M tokens) or `NERFWATCH_MAX_COST` to `none`.
3. In **Settings > Pages**, set the source to **GitHub Actions**.
4. Start it once from the **Actions** tab, or wait for the daily run at 06:23 UTC.

The workflow is skipped while `NERFWATCH_MODELS` is empty. To try the Pages setup without keys, run it by hand with **demo** ticked: it publishes the synthetic demo dashboard.

### As a GitHub Action

nerfwatch is also an Action for your own workflows. It installs nerfwatch, runs the suite, builds the dashboard in `site/` and sets the outputs `status` (`ok` or `drop`), `drops`, `results` and `site`. API keys go in through inputs from your secrets and are never written to results. All inputs are listed in [`action.yml`](action.yml).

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

Keep `results/` between runs (commit it, as above) so that each run is compared with the history. With `fail-on-drop: "true"` the job fails on a confirmed drop and GitHub notifies you.

## Commands

| Command | What it does |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Run the suite, append results to `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | Calls, tokens and cost of a run, without running it |
| `nerfwatch report [--fail-on-drop]` | Build `site/` (HTML, `data.json`, SVG charts and badges) and test for drops |
| `nerfwatch demo` | Offline end-to-end run on synthetic data |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Inspect and self-check the suite |
| `nerfwatch providers` | Providers and the environment variables they read |

Useful options for `run`: `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (provider-specific; Anthropic's current API rejects `top_p`), `--save-responses failed|all|none`. For `report`: `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

Models are named `provider:model`:

| Provider | Example | Key |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` or `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | none (`OLLAMA_BASE_URL` to change the address) |
| llama.cpp | `llamacpp:local` | none (start `llama-server` with `--jinja` for tool calls) |
| Other OpenAI-compatible | `compat:my-model` | `NERFWATCH_BASE_URL`, optional `NERFWATCH_API_KEY` |

## How it works

1. **A frozen suite.** Suite `v1` never changes. A test pins its SHA-256 hash, and any edit to a prompt, tool or grading rule has to ship as a new version, so a score never moves because the test moved. Every task carries a reference answer that must pass and known-wrong answers that must fail; `nerfwatch suite validate` checks all of them.
2. **Runs.** Each task runs `--repeats` times (default 3) with the provider's default sampling, because many current models reject `temperature`. Pass `--temperature` or `--effort` to pin them. API errors and timeouts are recorded as errors, not as failures.
3. **Grading.** Pure functions for math, instructions, long context and tool calls. Code answers run in a separate Python process in isolated mode, in a temporary folder, with a timeout and without your API keys in its environment.
4. **Baseline and window.** By default the first 7 days of data are the baseline and the latest day is the window (`--baseline rolling` compares with the 7 days before the window instead).
5. **The test.** Only tasks present in both are compared. Within each task, "nothing changed" means every attempt was equally likely to land in either window, so the number of current passes follows a hypergeometric distribution; nerfwatch convolves these per-task distributions into the exact distribution of the total (the exact form of the Cochran-Mantel-Haenszel test). This gives a one-sided p-value for the overall score and for each category, Holm-adjusted across the six.
6. **The verdict.** A scope is significant when its adjusted p is below 0.01 and it fell by at least 3 points. One significant day is a *possible drop*; significance again in the next, non-overlapping window (the next calendar day by default) makes a *confirmed drop*; a gap in the data resets it. The change gets a 95% interval from a stratified bootstrap.

One result line from the synthetic demo, with some fields left out:

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Comparison with alternatives

| | What it is | How nerfwatch differs |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | A careful, pre-registered daily benchmark of Claude Opus 5.5 (and Fable 5.2) as served through Claude Code on a subscription, with a calibrated private question panel, built on Inspect. | nerfwatch is a tool you point at any model and provider through its API, with an open suite that includes coding, tool calls and long context, and your own public history. For the Opus-in-Claude-Code question, read livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Frameworks for building and running evaluations. | nerfwatch is one ready, fixed regression monitor with scheduling, history and drop statistics built in. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | A macOS menu-bar app for Codex that checks whether the model you picked is the one answering, from Codex's own records and a random-number fingerprint. | nerfwatch measures how well a model does on a task suite, on any provider and OS; it does not identify which model answered. |
| Public leaderboards and arenas | Rankings of models at a point in time. | nerfwatch tracks one endpoint over time, as you call it. |

## FAQ

**Does a drop prove the provider nerfed the model?** No. It shows that the same tasks now pass less often, how sure that is, and where. Causes include quantization or routing changes, a new snapshot behind the same name, changed API defaults (for example reasoning effort), your own settings, or an outage. The dashboard shows the model version the API reported and your request settings, so some causes are visible.

**What leaves my machine?** Only the requests to the provider you name. No telemetry, no other network calls. Keys are read from environment variables and are never written to results.

**Is running model-written code safe?** The coding tasks run code the model wrote, on your machine: in a separate process, in a temporary folder, with a timeout and without your secrets in the environment, but it is not a sandbox. Run them in CI or a container, or use `--skip coding`. See [SECURITY.md](SECURITY.md).

**What does a run cost?** Run `nerfwatch estimate -m ...`. With the default 3 repeats it plans 234 calls, about 216k input and 47k output tokens; with the built-in price table that comes to about $0.16 for `openai:gpt-4.1-mini` and $1.79 for `anthropic:claude-opus-5-5`. These are estimates: reasoning models use more output tokens, and prices change.

**How small a drop can it see?** On the demo data a day's score has a 95% interval of about ±4 points with 3 repeats. Smaller drops need more repeats or a longer window (`--window-days 3`).

**The suite is public. Can a model be trained on it?** Yes. A memorized answer does not drift, so the tool still sees change over time, but absolute scores are not a leaderboard.

**Why might a healthy model show a possible drop?** The test runs every day, so a 1% false-positive rate still fires now and then. That is why a drop is only confirmed when it repeats on consecutive days.

## Contributing

Bug reports, new providers, graders and better statistics are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Suite changes ship as a new suite version. Run the tests with `python -m unittest discover -s tests -t .`.

## License

[MIT](LICENSE)

## Credits

- [livenerf](https://github.com/ninjahawk/livenerf) by ninjahawk showed how much people want a launch-day baseline and an honest daily series.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), for treating eval scores as measurements with uncertainty.
- The Wilson score interval, the Cochran-Mantel-Haenszel test and Holm's step-down procedure are standard statistics; nerfwatch implements them in plain Python.
- Two coding tasks follow public specifications: [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) and [Semantic Versioning 2.0.0](https://semver.org/).
