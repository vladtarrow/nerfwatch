# Contributing

Thanks for helping. nerfwatch is small on purpose: standard-library Python, no dependencies, one fixed suite per version.

## Set up

```bash
git clone https://github.com/vladtarrow/nerfwatch && cd nerfwatch
python -m unittest discover -s tests -t .
python -m nerfwatch suite validate
python -m nerfwatch demo --no-open
```

Everything runs offline against the mock provider. No API key is needed to develop or test.

## Rules

- **Suite versions are frozen.** Never edit a task, prompt, tool definition or grading rule in `nerfwatch/suite/v1/`. `tests/test_suite.py` pins the suite hash and fails if v1 changes. Put changed or new tasks into a new version (`v2`), and explain why in the pull request.
- **Every task ships with a reference answer that must pass and at least one known-wrong answer that must fail.** `nerfwatch suite validate` checks both.
- **No LLM judge.** Graders are deterministic code.
- **No dependencies and no telemetry.** Network calls go only to the provider the user names.
- **Tests for every change.** Providers are tested with a fake transport (see `tests/test_providers.py`); nothing in the test suite calls a real API.
- Keep Windows, macOS and Linux working. CI runs on all three.

## Good first contributions

- A provider that is not OpenAI-compatible.
- Better wording in a translated README.
- A new grader check with tests.
- Statistics: sequential tests, power estimates, a minimum-detectable-effect helper.

Commit messages follow `type: summary` (`feat:`, `fix:`, `docs:`, `test:`, `ci:`).
