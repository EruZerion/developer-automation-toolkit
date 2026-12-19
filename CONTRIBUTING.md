# Contributing

Thanks for taking the time to contribute to Developer Automation Toolkit.

## Code of conduct

By participating you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## How to contribute

1. Open an issue describing the bug or the feature you have in mind.
2. Fork the repository and create a topic branch: `fix/restore-checksum` or
   `feat/date-organizer`.
3. Make your change, add or update tests, and run the suite locally.
4. Open a pull request against `main` with a short description and the test
   command output.

## Development setup

There is nothing to install - the toolkit uses the Python standard library only:

```bash
git clone https://github.com/EruZerion/developer-automation-toolkit.git
cd developer-automation-toolkit
python -m unittest discover -s tests -v
python -m devkit --help
```

Supported interpreters: Python 3.10+ on Windows, Linux and macOS.

## Guidelines

- **Stdlib only.** Do not add third-party runtime dependencies.
- **Tests are required.** Every behavior change needs a test. Filesystem tests
  must use `tempfile.TemporaryDirectory` so they never touch real files.
- **Safety first.** New commands must be non-destructive by default, support a
  dry-run where relevant, and never overwrite existing files silently.
- **No secrets.** Never commit credentials, tokens or private keys - the audit
  command will flag them.
- **Style.** Keep modules focused, use type hints with
  `from __future__ import annotations`, and write docstrings for public
  functions. Lines should stay under 120 characters.
- **Machine-readable output.** Inspection commands should keep supporting
  `--json`.

## Commit messages

Use a short imperative subject line, optionally prefixed with the area:

```
organizer: report collisions instead of overwriting
backup: reject symlink entries on restore
docs: add restore example to README
```

## Pull request checklist

- [ ] Tests added or updated.
- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] No new third-party dependencies.
- [ ] README / docs updated when behavior changes.
- [ ] No secrets or personal data in the diff.

## Reporting bugs

Include the command you ran, the expected result, the actual result, and your
Python version and operating system.
