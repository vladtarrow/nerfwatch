# Changelog

## v0.1.0 (2026-11-30)

First release.

- Suite v1: 78 deterministic, auto-graded tasks (coding 20, math 20, instruction following 18, long context 8, tool calls 12), frozen by a pinned hash.
- Providers: OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp, any OpenAI-compatible server, and an offline mock.
- `nerfwatch run` with a cost estimate before every run, `--max-cost`, retries and JSONL results.
- `nerfwatch report`: static dashboard with 95% intervals, per-category charts, output-token tracking, an exact stratified drop test with Holm correction and confirmation across days.
- `nerfwatch demo`: offline end-to-end run on synthetic data.
- GitHub Actions workflow for daily runs, committed history and GitHub Pages; off until configured.
