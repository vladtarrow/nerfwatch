# Changelog

## v0.1.2 (2026-11-30)

- GitHub Action (`action.yml`, "nerfwatch model regression check"): runs the suite against the models you name, takes API keys as inputs, writes JSONL results, optionally builds the dashboard and sets the outputs `status`, `drops`, `results` and `site`. `fail-on-drop` fails the job on a confirmed drop.
- CI runs the Action against mock models on Linux and Windows, including a history with a degraded model.
- README: usage example for the Action, in all 7 languages.
- Suite v1 is unchanged (same hash).

## v0.1.1 (2026-11-30)

- Release workflow: pushing a `v*` tag runs the tests, builds the sdist and wheel, and publishes a GitHub Release with this changelog section as notes and both files attached.
- The scheduled workflow's fallback install now pins v0.1.1.
- Suite v1 is unchanged (same hash), so results from v0.1.0 stay comparable.

## v0.1.0 (2026-11-30)

First release.

- Suite v1: 78 deterministic, auto-graded tasks (coding 20, math 20, instruction following 18, long context 8, tool calls 12), frozen by a pinned hash.
- Providers: OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp, any OpenAI-compatible server, and an offline mock.
- `nerfwatch run` with a cost estimate before every run, `--max-cost`, retries and JSONL results.
- `nerfwatch report`: static dashboard with 95% intervals, per-category charts, output-token tracking, an exact stratified drop test with Holm correction and confirmation across days.
- `nerfwatch demo`: offline end-to-end run on synthetic data.
- GitHub Actions workflow for daily runs, committed history and GitHub Pages; off until configured.
