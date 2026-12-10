# fastapi-class-router

[![PyPI version](https://img.shields.io/pypi/v/fastapi-class-router.svg)](https://pypi.org/project/fastapi-class-router/)
[![Python versions](https://img.shields.io/pypi/pyversions/fastapi-class-router.svg)](https://pypi.org/project/fastapi-class-router/)
[![CI](https://github.com/Sokirlov/FastApi_Class_Router/actions/workflows/ci.yml/badge.svg)](https://github.com/Sokirlov/FastApi_Class_Router/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Sokirlov/FastApi_Class_Router/blob/main/LICENSE)
[![Typed](https://img.shields.io/badge/typing-typed-green.svg)](https://peps.python.org/pep-0561/)

**Class-based views (controllers) for [FastAPI](https://fastapi.tiangolo.com/).**

Group related endpoints into a class, declare shared dependencies **once** in
`__init__`, and get a regular `APIRouter` back. Everything FastAPI does
(validation, dependency injection, OpenAPI docs, `response_model`, background
tasks, …) keeps working exactly as before.

```python
from fastapi import Depends, FastAPI
from fastapi_class_router import ClassRouter, get, post


class UserController(ClassRouter, prefix="/users", tags=["Users"]):
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db  # resolved by FastAPI for every request

    @get("/")
    async def list_users(self) -> list[UserOut]:
        return self.db.query(User).all()

    @post("/", status_code=201)
    async def create_user(self, body: UserCreate) -> UserOut:
        ...


app = FastAPI()
app.include_router(UserController.as_router())
```

---

## Table of contents

- [Why](#why)
- [Features](#features)
- [Installation](#installation)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Controller options](#controller-options)
- [Route decorators](#route-decorators)
- [Dependency injection](#dependency-injection)
- [Response models](#response-models)
- [Registering controllers](#registering-controllers)
- [Inheritance and mixins](#inheritance-and-mixins)
- [Using with dependency-injector](#using-with-dependency-injector)
- [API reference](#api-reference)
- [Limitations](#limitations)
- [Development](#development)
- [Changelog](#changelog)
- [License](#license)

---

## Why

With plain FastAPI, every endpoint that needs the database session, the current
user and a settings object has to repeat the same three `Depends(...)`
parameters. `fastapi-class-router` lets you declare them once in the
controller's `__init__` and use them as `self.db`, `self.user`, … in every
method.

## Features

- `@get`, `@post`, `@put`, `@patch`, `@delete`, `@head`, `@options`, `@trace`
  and `@api_route` decorators for methods.
- `__init__` dependencies are resolved **per request** by FastAPI's own
  dependency system, including `yield` dependencies, async dependencies,
  `Annotated[...]`, `Header()`, `Query()`, security schemes, and so on.
- A new controller instance is created for every request, so it is safe to
  store request-scoped state on `self`.
- Full `APIRouter` compatibility: `prefix`, `tags`, `dependencies`,
  `responses` on the class, and every `add_api_route` keyword on the decorators.
- Return annotations work as `response_model`, just like in plain FastAPI.
- Route inheritance: share CRUD logic in a base class or combine mixins.
- Sync and async methods.
- Works with `from __future__ import annotations`.
- Fully typed (`py.typed`), no dependencies besides FastAPI.

## Installation

```bash
pip install fastapi-class-router
```

or with [uv](https://docs.astral.sh/uv/):

```bash
uv add fastapi-class-router
```

Requires Python 3.10+ and FastAPI 0.100+ (Pydantic v1 and v2 are both supported).

## Quick start

```python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from fastapi_class_router import ClassRouter, delete, get, post

app = FastAPI()


# ── Schemas ──────────────────────────────────────────────────────────────────
class ItemOut(BaseModel):
    id: int
    name: str


class ItemCreate(BaseModel):
    name: str


# ── Dependencies ─────────────────────────────────────────────────────────────
_DB: dict[int, dict] = {1: {"id": 1, "name": "Apple"}}


def get_db() -> dict[int, dict]:
    return _DB  # replace with a real session


# ── Controller ───────────────────────────────────────────────────────────────
class ItemController(ClassRouter, prefix="/items", tags=["Items"]):
    def __init__(self, db: dict = Depends(get_db)):
        self.db = db

    @get("/")
    async def list_items(self) -> list[ItemOut]:
        return list(self.db.values())

    @get("/{item_id}")
    async def get_item(self, item_id: int) -> ItemOut:
        if item_id not in self.db:
            raise HTTPException(status_code=404, detail="Item not found")
        return self.db[item_id]

    @post("/", status_code=201)
    async def create_item(self, body: ItemCreate) -> ItemOut:
        item = {"id": max(self.db, default=0) + 1, "name": body.name}
        self.db[item["id"]] = item
        return item

    @delete("/{item_id}", status_code=204)
    async def delete_item(self, item_id: int) -> None:
        self.db.pop(item_id, None)


app.include_router(ItemController.as_router())
```

Run it with `uvicorn main:app --reload` and open <http://127.0.0.1:8000/docs>.

More complete, runnable examples live in the
[`examples/`](https://github.com/Sokirlov/FastApi_Class_Router/tree/main/examples)
folder.

## How it works

For every decorated method the library builds a normal FastAPI endpoint whose
signature is:

- one hidden parameter that is `Depends(<controller factory>)`, where the
  factory has the same parameters as your `__init__`;
- followed by the method's own parameters (path, query, body, dependencies…).

FastAPI therefore resolves `__init__` dependencies and method parameters in
one go, creates the controller, and calls the method on it. Because
`__init__` parameters are hidden behind one dependency, an `__init__`
parameter and a method parameter may even share a name.

## Controller options

Pass these as keyword arguments in the class definition. They are forwarded
to `APIRouter`:

| Argument       | Type                         | Description                                         |
|----------------|------------------------------|-----------------------------------------------------|
| `prefix`       | `str`                        | URL prefix for every route. Must start with `/` and must not end with `/`. |
| `tags`         | `list[str \| Enum]`          | OpenAPI tags for every route.                       |
| `dependencies` | `Sequence[Depends]`          | Dependencies run for every route (guards, auth, …). Their return values are discarded. |
| `responses`    | `dict[int \| str, dict]`     | Extra OpenAPI responses for every route.            |

```python
class AdminController(
    ClassRouter,
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin)],
    responses={403: {"description": "Forbidden"}},
):
    ...
```

A subclass inherits these options from its parent unless it passes its own;
`prefix=""` removes an inherited prefix.

## Route decorators

`get`, `post`, `put`, `patch`, `delete`, `head`, `options` and `trace` take
the path and then any keyword argument of
[`APIRouter.add_api_route`](https://fastapi.tiangolo.com/reference/apirouter/):

```python
@get(
    "/",
    response_model=list[ItemOut],
    status_code=200,
    summary="List all items",
    description="Returns every item.",  # defaults to the method's docstring
    response_description="The items",
    deprecated=False,
    operation_id="list_items",
    include_in_schema=True,
    tags=["Extra tag"],  # added to the class tags
    dependencies=[Depends(rate_limit)],
    responses={429: {"description": "Too many requests"}},
    response_class=ORJSONResponse,
    name="items:list",
)
async def list_items(self): ...
```

Use `api_route` to serve several HTTP methods from one method:

```python
from fastapi import Request
from fastapi_class_router import api_route

@api_route("/ping", methods=["GET", "POST"])
async def ping(self, request: Request) -> dict:
    return {"method": request.method}
```

Decorators must be applied to regular instance methods; using them on a
`staticmethod` or `classmethod` raises `TypeError`.

## Dependency injection

### Controller-level (shared by every route)

```python
from typing import Annotated
from fastapi import Depends, Header


class ReportController(ClassRouter, prefix="/reports"):
    def __init__(
        self,
        db: Annotated[Session, Depends(get_db)],
        user: Annotated[User, Depends(get_current_user)],
        x_request_id: Annotated[str | None, Header()] = None,
    ):
        self.db = db
        self.user = user
        self.request_id = x_request_id

    @get("/")
    async def list_reports(self) -> list[ReportOut]:
        return self.db.query(Report).filter_by(owner_id=self.user.id).all()
```

`yield` dependencies work as usual: the cleanup code runs after the response
is sent.

### Route-level (one endpoint only)

```python
@get("/export")
async def export(self, fmt: str = Depends(parse_format)) -> FileResponse:
    ...
```

Both levels can be combined. FastAPI's per-request dependency cache is shared
between them, so a dependency used in `__init__` and in a method is only
called once per request.

### Guards (no return value needed)

```python
class InternalController(ClassRouter, prefix="/internal", dependencies=[Depends(verify_api_key)]):
    ...
```

## Response models

Exactly like plain FastAPI:

- A return annotation (`-> ItemOut`) is used as the response model, so extra
  fields are filtered out and the schema shows up in OpenAPI.
- An explicit `response_model=` on the decorator takes precedence.
- `response_model=None` turns response validation off.

## Registering controllers

### Directly on the app

```python
app.include_router(ItemController.as_router())
```

`as_router(**kwargs)` passes extra keyword arguments to the `APIRouter`
constructor, for example `as_router(default_response_class=ORJSONResponse)`.
It returns a new router every time, so you can mount the same controller
under several prefixes.

### On an existing router (API versioning)

```python
from fastapi import APIRouter

v1 = APIRouter(prefix="/api/v1")
ItemController.attach_to(v1)
UserController.attach_to(v1)
app.include_router(v1)
```

`attach_to(router, **kwargs)` passes extra keyword arguments to
`router.include_router`, for example `attach_to(v1, prefix="/legacy")`.

## Inheritance and mixins

Routes are inherited. A subclass can:

- **override the logic** of an inherited route by redefining the method (the
  decorator is not needed; path and options are kept);
- **change the route** by redefining the method with a new decorator;
- **remove** an inherited route by setting the attribute to `None`.

```python
class BaseCRUD(ClassRouter):
    model: type

    def __init__(self, db: Session = Depends(get_db)):
        self.db = db

    @get("/")
    async def list(self):
        return self.db.query(self.model).all()

    @delete("/{obj_id}", status_code=204)
    async def remove(self, obj_id: int) -> None:
        ...


class ProductController(BaseCRUD, prefix="/products", tags=["Products"]):
    model = Product

    async def list(self):  # same route, new logic
        products = await super().list()
        return [p for p in products if p.visible]


class AuditLogController(BaseCRUD, prefix="/audit"):
    model = AuditLog
    remove = None  # audit records cannot be deleted
```

Several mixins can be combined; when two bases define the same route, the
left-most base wins (as in Python's MRO).

## Using with dependency-injector

Controllers work with
[python-dependency-injector](https://python-dependency-injector.ets-labs.org/):
decorate `__init__` with `@inject` and use `Depends(Provide[...])`.

```python
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject


class Container(containers.DeclarativeContainer):
    wiring_config = containers.WiringConfiguration(modules=[__name__])
    user_repository = providers.Singleton(UserRepository)


class UserController(ClassRouter, prefix="/users"):
    @inject
    def __init__(self, repo: UserRepository = Depends(Provide[Container.user_repository])):
        self.repo = repo

    @get("/")
    async def list_users(self) -> list[UserOut]:
        return self.repo.all()


container = Container()  # create the container (wiring) before as_router()
app = FastAPI()
app.include_router(UserController.as_router())
```

See the
[full example](https://github.com/Sokirlov/FastApi_Class_Router/blob/main/examples/example_python_dependency_injector.py).

## API reference

### `class ClassRouter`

Base class for controllers. Class keyword arguments: `prefix`, `tags`,
`dependencies`, `responses` (see [Controller options](#controller-options)).

| Method                                         | Description                                                  |
|------------------------------------------------|--------------------------------------------------------------|
| `ClassRouter.as_router(**router_kwargs)`       | Build a new `APIRouter` with all routes of the controller.  |
| `ClassRouter.attach_to(router, **include_kwargs)` | Include the controller's routes into an existing `APIRouter`. |

### Decorators

| Decorator                                  | HTTP method(s)          |
|--------------------------------------------|-------------------------|
| `get(path, **kwargs)`                      | `GET`                   |
| `post(path, **kwargs)`                     | `POST`                  |
| `put(path, **kwargs)`                      | `PUT`                   |
| `patch(path, **kwargs)`                    | `PATCH`                 |
| `delete(path, **kwargs)`                   | `DELETE`                |
| `head(path, **kwargs)`                     | `HEAD`                  |
| `options(path, **kwargs)`                  | `OPTIONS`               |
| `trace(path, **kwargs)`                    | `TRACE`                 |
| `api_route(path, methods=None, **kwargs)`  | any; defaults to `GET`  |

`fastapi_class_router.__version__` holds the installed version.

## Limitations

- A controller is instantiated by FastAPI, so `__init__` may only take
  parameters FastAPI can resolve (dependencies, query/header/cookie params, …).
  `*args` / `**kwargs` are ignored, and positional-only parameters are not
  supported.
- Route decorators work only on regular instance methods.
- Routes are collected when the class is created and registered when you call
  `as_router()` / `attach_to()`. Methods added to the class later are not
  picked up.

## Development

```bash
git clone https://github.com/Sokirlov/FastApi_Class_Router.git
cd FastApi_Class_Router
uv sync          # creates .venv with dev dependencies
make check       # ruff + mypy + pytest
make cov         # tests with coverage
```

See [CONTRIBUTING.md](https://github.com/Sokirlov/FastApi_Class_Router/blob/main/CONTRIBUTING.md)
for details and the release checklist.

## Changelog

See [CHANGELOG.md](https://github.com/Sokirlov/FastApi_Class_Router/blob/main/CHANGELOG.md).

## License

[MIT](https://github.com/Sokirlov/FastApi_Class_Router/blob/main/LICENSE) © Kyrylo Sokolov
