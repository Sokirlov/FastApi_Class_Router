# Contributing

Thanks for your interest in `fastapi-class-router`!

## Setup

The project uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Sokirlov/FastApi_Class_Router.git
cd FastApi_Class_Router
uv sync                       # create .venv with all dev dependencies
uv run pre-commit install     # optional: run ruff on every commit
```

## Everyday commands

| Command          | What it does                              |
|------------------|-------------------------------------------|
| `make format`    | Format and auto-fix with ruff             |
| `make lint`      | Lint and check formatting                 |
| `make typecheck` | `mypy --strict` on `src` and `tests`      |
| `make test`      | Run the test suite                        |
| `make cov`       | Tests with a coverage report              |
| `make check`     | Everything CI runs                        |
| `make run`       | Start the example app on port 8088        |

## Pull requests

1. Create a branch from `main`.
2. Add tests for every bug fix or feature (`tests/unit/`).
3. Run `make check`.
4. Add a line to the `[Unreleased]` section of `CHANGELOG.md`.

## Release checklist

1. Update `version` in `pyproject.toml` (`uv version --bump minor` also works).
2. Move the `[Unreleased]` entries in `CHANGELOG.md` under the new version.
3. `make check` and `make build`; inspect `dist/`.
4. Optional: `make publish-test` and install from TestPyPI to check it.
5. Commit, tag `vX.Y.Z` and push the tag. Creating a GitHub release for the tag
   runs `.github/workflows/publish.yml`, which publishes to PyPI with
   [trusted publishing](https://docs.pypi.org/trusted-publishers/) (no token
   needed once the publisher is configured on PyPI).
   Manual alternative: `make publish` with `UV_PUBLISH_TOKEN` set.
