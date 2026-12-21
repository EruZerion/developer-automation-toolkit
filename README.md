# Developer Automation Toolkit

> Offline, dependency-free developer workflow automation for Python 3.

`devkit` is a small command line toolkit that takes care of the boring repository
chores: sorting a messy folder, scaffolding a new project, checking the local
toolchain, creating verified backups, generating README files and auditing a
repository for missing files, oversized files and accidentally committed
credentials.

It is built with the Python standard library only - no `pip install` step, no
network access and no hidden runtime requirements.

## 📸 Preview

![preview](docs/preview-developer-automation-toolkit.png)

Keluaran nyata dari `python -m devkit --version`, `envcheck` dan `audit .`.

## Features

- **Organize by extension** - group files into `images/`, `documents/`, `code/`,
  ... folders. Dry-run by default; existing files are never overwritten unless
  you explicitly ask for it.
- **Project scaffolding** - generate `python-cli`, `node-cli` or `docs-only`
  skeletons, complete with README, `.gitignore` and a runnable test suite for the
  generated project.
- **Environment checks** - report Python, Node and Git versions plus any
  commands you require, as human-readable text or JSON.
- **Verified backups** - zip a directory together with a `manifest.json` that
  stores the SHA-256 digest and size of every file.
- **Safe restore** - reject absolute paths, `..` traversal and symlink entries,
  verify checksums, and never overwrite existing files unless asked.
- **README generation** - render a polished README from a tiny `project.json`.
- **Repository audit** - check required files, flag large files and scan for
  common secret patterns (AWS key IDs, private keys, generic `api_key = ...`,
  GitHub/Slack tokens) with severity levels and redacted values.
- **Machine-readable output** - every subcommand that inspects something
  supports `--json`.

## Requirements

- Python 3.10 or newer.
- No third-party packages. `node` and `git` are detected by `envcheck` but are
  optional.

## Installation

```bash
git clone https://github.com/EruZerion/developer-automation-toolkit.git
cd developer-automation-toolkit
python -m devkit --help
```

There is nothing to install: the `devkit` package has no external dependencies.
If you prefer a shorter command, add an alias or a small wrapper script:

```bash
alias devkit="python -m devkit"
```

## Usage

```
python -m devkit [-h] [--version] COMMAND ...
```

| Command | Purpose |
| --- | --- |
| `organize` | Sort files into category folders (dry-run by default). |
| `scaffold` | Generate a project skeleton from a template. |
| `envcheck` | Check python/node/git versions and required commands. |
| `backup` | Zip a directory with a SHA-256 manifest. |
| `restore` | Restore a backup archive safely. |
| `readme` | Generate a README from `project.json`. |
| `audit` | Audit a repository for missing files, large files and secrets. |

### `organize`

```bash
# Preview only - this is the default, nothing is moved
python -m devkit organize ~/Downloads

# Move files into their category folders
python -m devkit organize ~/Downloads --apply

# Explicitly allow collisions to be overwritten
python -m devkit organize ~/Downloads --apply --force

# Machine-readable report
python -m devkit organize ~/Downloads --json
```

Files without a known extension go to `other/`. Dotfiles are skipped unless
`--include-hidden` is passed.

### `scaffold`

```bash
# List the available templates
python -m devkit scaffold --list

# Create a Python CLI project
python -m devkit scaffold python-cli ./my-tool --name my-tool

# Create a Node.js CLI project
python -m devkit scaffold node-cli ./my-node-tool

# Documentation-only repository
python -m devkit scaffold docs-only ./my-docs
```

Templates refuse to write into a non-empty directory. Use `--force` if you really
want to merge into one.

### `envcheck`

```bash
python -m devkit envcheck
python -m devkit envcheck --require docker --min-python 3.10
python -m devkit envcheck --json
```

Exit code is `0` when every *required* check passes, `1` otherwise. Missing
optional tools (`node`, `git`) do not fail the report.

### `backup` and `restore`

```bash
python -m devkit backup ./src -o ./backups/src-2026-01-01.zip
python -m devkit restore ./backups/src-2026-01-01.zip ./restored

# Restore over existing files
python -m devkit restore ./backups/src-2026-01-01.zip ./restored --force
```

`manifest.json` inside the archive records each file's size and SHA-256 digest.
Restore validates every entry before writing anything:

- absolute paths (`/etc/passwd`, `C:\Windows\...`) are rejected,
- `..` path traversal is rejected,
- symlink entries are rejected,
- files whose checksum does not match the manifest are reported and skipped.

### `readme`

```bash
# Write README.md next to project.json
python -m devkit readme ./examples/project.json -o README.md

# Print instead of writing
python -m devkit readme ./examples/project.json --stdout
```

Supported keys: `name` (required), `description`, `features`, `requirements`,
`install`, `commands` (objects with `name`, `description`, `example`), `usage`,
`structure`, `testing`, `roadmap`, `contributing`, `license`, `author`.

### `audit`

```bash
python -m devkit audit .
python -m devkit audit . --require pyproject.toml --require README.md
python -m devkit audit . --max-size 524288 --json
python -m devkit audit . --no-secrets
```

Findings carry a severity (`critical`, `high`, `medium`, `low`, `info`) and a
category (`missing-file`, `large-file`, `secret`). Matched secret values are
redacted in the output - only the first four characters are shown.

Exit code is `0` when nothing of medium severity or worse is found, `1`
otherwise.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success / no blocking findings. |
| `1` | Findings, skipped work with errors, or an operation failed. |
| `2` | Invalid command line usage. |

## Project structure

```
developer-automation-toolkit/
├── devkit/
│   ├── __init__.py       # package metadata
│   ├── __main__.py       # python -m devkit entry point
│   ├── audit.py          # repository audit + secret patterns
│   ├── backup.py         # zip backup, verify, safe restore
│   ├── cli.py            # argparse subcommands
│   ├── envcheck.py       # toolchain and version checks
│   ├── organizer.py      # extension-based file organizer
│   ├── readme_gen.py     # project.json -> README.md
│   └── scaffold.py       # built-in project templates
├── examples/
│   └── project.json      # sample spec for the readme subcommand
├── tests/
│   ├── test_audit.py
│   ├── test_backup.py
│   ├── test_cli.py
│   ├── test_envcheck.py
│   ├── test_organizer.py
│   ├── test_readme_gen.py
│   └── test_scaffold.py
├── .gitignore
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
└── SECURITY.md
```

## Safety notes

- **Dry-run by default.** `organize` only prints a plan unless `--apply` is
  given; there is no destructive default anywhere in the toolkit.
- **No silent overwrites.** Collisions are skipped and reported. Overwriting
  requires `--force`.
- **Backups are verified.** Restore checks the SHA-256 manifest before writing a
  file and reports corruption instead of trusting the archive.
- **Archives are untrusted input.** Restore rejects absolute paths, `..`
  traversal, symlink entries and anything that would land outside the destination.
- **Secrets stay secret.** Audit redacts matched credential values; it never
  prints the full secret.
- **No network access.** Every command works offline.

## Testing

The test suite uses `unittest` and `tempfile.TemporaryDirectory` for every
filesystem test, so it never touches your real files:

```bash
python -m unittest discover -s tests -v
```

Current result on Python 3.14 (Windows):

```
Ran 84 tests in 0.906s

OK
```

## Roadmap

- [ ] Plugin-style templates discovered from a `templates/` folder.
- [ ] `organize --by-date` and custom category mappings from a config file.
- [ ] Incremental backups (only files changed since the last manifest).
- [ ] More secret patterns and inline `devkit: ignore` annotations.
- [ ] `audit --fix` for creating missing repository boilerplate.
- [ ] Packaging as an installable console script (`devkit` entry point).

## Contributing

Issues and pull requests are welcome - see [CONTRIBUTING.md](CONTRIBUTING.md).
Please read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before participating, and
report security issues according to [SECURITY.md](SECURITY.md).

## License

MIT License - see [LICENSE](LICENSE). Copyright (c) 2026 EruZerion.
