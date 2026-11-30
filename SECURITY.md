# Security

## What nerfwatch does on your machine

- **Network:** it sends requests only to the provider in each `--model` (for example `api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `openrouter.ai`, `api.deepseek.com`, or the local address of Ollama or llama.cpp). There is no telemetry and no update check.
- **API keys:** read from environment variables only, sent only to that provider, never written to `results/`, logs or the report. Error messages are cut from the provider's response and do not include request headers.
- **Files:** it writes JSON lines under `results/` and the dashboard under `site/` (or the folders you pass). Failed replies are stored in `results/` by default so you can see why a task failed; use `--save-responses none` to store none.
- **Model-written code:** the 20 coding tasks run code written by the model. The code runs in a separate Python process in isolated mode (`-I`), in a fresh temporary folder, with a timeout after which the whole process tree is killed, with an environment that contains no API keys or other secrets, and on Linux and macOS with a 2 GiB memory limit. **This is not a sandbox**: the code runs as your user and could read files or use the network. Run nerfwatch in CI (the provided workflow uses a fresh GitHub-hosted runner every day) or in a container, or skip these tasks with `--skip coding`.

## Reporting a vulnerability

Please report it privately through GitHub's private vulnerability reporting on this repository (Security > Report a vulnerability). If that option is not available, open an issue that only says you have a security report, without details, and ask for a private way to send it.
