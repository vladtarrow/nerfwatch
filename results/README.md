# results/

`nerfwatch run` appends one JSON line per attempt here, one file per run: `results/<model>/<run id>.jsonl`. Commit this folder to keep a public, timestamped history; `nerfwatch report` reads every `*.jsonl` file below it.

The scheduled workflow in `.github/workflows/nerfwatch.yml` writes its results here once you configure it. Until then this folder is empty.
