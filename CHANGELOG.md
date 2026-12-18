# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- CI: least-privilege permissions, concurrency cancel, uv cache, single `ci-ok` check.
- Release workflow: separate build and publish jobs, the release tag must match
  the `pyproject.toml` version, `twine check` before upload.
- Added a manual TestPyPI workflow and Dependabot for actions and uv.

## [0.2.0] - 2026-12-10

### Fixed

- **Class options were ignored.** `prefix`, `tags`, `dependencies` and
  `responses` passed in the class definition had no effect since 0.1.3,
  because the metaclass did not forward them to `__init_subclass__`.
  Routes were mounted without prefix, guards in `dependencies` never ran.
- **Controllers without `__init__` were unusable.** The `*args` / `**kwargs`
  of `object.__init__` became required query parameters, so every request
  returned `422`.
- **Name clash between `__init__` and method parameters.** A method
  parameter with the same name as an `__init__` parameter raised
  `ValueError: duplicate parameter name` at registration. The controller is now
  injected through a single hidden dependency.
- **Return annotations were dropped.** `-> Model` was not used as the
  `response_model`, so responses were not filtered (fields such as passwords
  could leak) and the OpenAPI schema was missing.
- **Overriding an inherited route without the decorator** silently kept
  serving the parent's implementation. The subclass method is now used.
- `response_model=None` now disables response validation, as in FastAPI.
- `__version__` reported `0.1.3` in the 0.1.4 release; it now comes from the
  installed package metadata.
- `requires-python` was `>=3.13` although 3.10–3.12 were advertised; it is now
  `>=3.10` and tested on 3.10–3.14.
- `examples/example_python_dependency_injector.py` failed with `NameError`
  (missing imports and container); it is now a complete, working example.
- Ruff `exclude` replaced the default excludes, so `.venv` was linted.

### Added

- `head`, `options`, `trace` and `api_route` (several methods at once)
  decorators.
- `as_router(**router_kwargs)` forwards options to `APIRouter`;
  `attach_to(router, **include_kwargs)` forwards options to `include_router`.
- Setting an inherited route attribute to `None` removes the route.
- Clear `TypeError` for decorators on `staticmethod`/`classmethod` and for
  positional-only parameters; `ValueError` for an invalid `prefix`.
- String annotations (`from __future__ import annotations`) are resolved
  eagerly, which also makes them work on older FastAPI versions.
- Test suite extended from 38 to 88 tests (99% coverage), including
  regression tests for every bug above and smoke tests for the examples.
- Full documentation in the README, `CONTRIBUTING.md`, this changelog,
  GitHub Actions for CI and trusted publishing to PyPI.

### Changed

- With multiple inheritance, the left-most base now wins when two bases define
  the same route (previously the right-most base won), matching Python's MRO.
- Packaging metadata: SPDX license expression, Python 3.13/3.14 classifiers,
  `Development Status :: 4 - Beta`, project URLs (changelog, issues).
- `exemples/` renamed to `examples/`; the build uses `uv build` / `uv publish`.

## [0.1.4]

- Packaging update. Contains the class options bug described above.

## [0.1.3]

- Code cleanup. Introduced the class options bug described above.

## [0.1.2] and earlier

- Early releases with `ClassRouter` and `get`/`post`/`put`/`patch`/`delete`.

[Unreleased]: https://github.com/Sokirlov/FastApi_Class_Router/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Sokirlov/FastApi_Class_Router/releases/tag/v0.2.0
[0.1.4]: https://pypi.org/project/fastapi-class-router/0.1.4/
[0.1.3]: https://pypi.org/project/fastapi-class-router/0.1.3/
[0.1.2]: https://pypi.org/project/fastapi-class-router/0.1.2/
