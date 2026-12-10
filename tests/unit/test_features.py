"""
Tests for less common features and edge cases.
"""

from collections.abc import Generator
from typing import Annotated, Any

import pytest
from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import PlainTextResponse
from fastapi.testclient import TestClient

from fastapi_class_router import (
    ClassRouter,
    __version__,
    api_route,
    get,
    head,
    options,
    post,
)
from tests.unit.conftest import make_client


def _openapi(ctrl: type[ClassRouter]) -> dict[str, Any]:
    app = FastAPI()
    app.include_router(ctrl.as_router())
    result: dict[str, Any] = TestClient(app).get("/openapi.json").json()
    return result


class TestVersion:
    def test_version_matches_metadata(self) -> None:
        from importlib.metadata import version

        assert __version__ == version("fastapi-class-router")


class TestInstanceLifecycle:
    def test_init_runs_once_per_request(self) -> None:
        calls = {"n": 0}

        class Ctrl(ClassRouter, prefix="/once"):
            def __init__(self) -> None:
                calls["n"] += 1

            @get("/")
            def index(self) -> dict[str, bool]:
                return {}

        c = make_client(Ctrl)
        c.get("/once/")
        c.get("/once/")
        assert calls["n"] == 2

    def test_yield_dependency_cleanup_runs(self) -> None:
        events: list[str] = []

        def session() -> Generator[str, None, None]:
            events.append("open")
            yield "session"
            events.append("close")

        class Ctrl(ClassRouter, prefix="/yield"):
            def __init__(self, s: str = Depends(session)) -> None:
                self.s = s

            @get("/")
            async def index(self) -> dict[str, str]:
                events.append("handler")
                return {"s": self.s}

        assert make_client(Ctrl).get("/yield/").json() == {"s": "session"}
        assert events == ["open", "handler", "close"]

    def test_async_init_dependency(self) -> None:
        async def adep() -> str:
            return "async"

        class Ctrl(ClassRouter, prefix="/adep"):
            def __init__(self, v: str = Depends(adep)) -> None:
                self.v = v

            @get("/")
            def index(self) -> dict[str, str]:
                return {"v": self.v}

        assert make_client(Ctrl).get("/adep/").json() == {"v": "async"}

    def test_dependency_shared_between_init_and_method(self) -> None:
        """FastAPI's per-request dependency cache is shared by both levels."""
        calls = {"n": 0}

        def dep() -> int:
            calls["n"] += 1
            return calls["n"]

        class Ctrl(ClassRouter, prefix="/cache"):
            def __init__(self, a: int = Depends(dep)) -> None:
                self.a = a

            @get("/")
            def index(self, b: int = Depends(dep)) -> dict[str, int]:
                return {"a": self.a, "b": b}

        assert make_client(Ctrl).get("/cache/").json() == {"a": 1, "b": 1}


class TestAnnotated:
    def test_annotated_dependencies(self) -> None:
        def user() -> str:
            return "alice"

        def flag() -> bool:
            return True

        class Ctrl(ClassRouter, prefix="/ann"):
            def __init__(self, u: Annotated[str, Depends(user)]) -> None:
                self.u = u

            @get("/")
            def index(self, f: Annotated[bool, Depends(flag)]) -> dict[str, Any]:
                return {"u": self.u, "f": f}

        assert make_client(Ctrl).get("/ann/").json() == {"u": "alice", "f": True}

    def test_header_in_init(self) -> None:
        class Ctrl(ClassRouter, prefix="/hdr"):
            def __init__(self, x_token: Annotated[str, Header()]) -> None:
                self.token = x_token

            @get("/")
            def index(self) -> dict[str, str]:
                return {"token": self.token}

        c = make_client(Ctrl)
        assert c.get("/hdr/", headers={"x-token": "abc"}).json() == {"token": "abc"}
        assert c.get("/hdr/").status_code == 422


class TestParameters:
    def test_required_after_default(self) -> None:
        class Ctrl(ClassRouter, prefix="/params"):
            @get("/")
            def index(self, a: int = 1, *, b: int) -> dict[str, int]:
                return {"a": a, "b": b}

        c = make_client(Ctrl)
        assert c.get("/params/?b=2").json() == {"a": 1, "b": 2}
        assert c.get("/params/").status_code == 422

    def test_request_object(self) -> None:
        class Ctrl(ClassRouter, prefix="/req"):
            @get("/")
            def index(self, request: Request) -> dict[str, str]:
                return {"path": request.url.path}

        assert make_client(Ctrl).get("/req/").json() == {"path": "/req/"}

    def test_var_args_are_ignored(self) -> None:
        class Ctrl(ClassRouter, prefix="/var"):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                pass

            @get("/")
            def index(self, *args: Any, **kwargs: Any) -> dict[str, bool]:
                return {"ok": True}

        assert make_client(Ctrl).get("/var/").json() == {"ok": True}

    def test_path_and_body_together(self) -> None:
        from pydantic import BaseModel

        class Body(BaseModel):
            name: str

        class Ctrl(ClassRouter, prefix="/pb"):
            @post("/{item_id}")
            async def update(self, item_id: int, body: Body) -> dict[str, Any]:
                return {"id": item_id, "name": body.name}

        r = make_client(Ctrl).post("/pb/5", json={"name": "x"})
        assert r.json() == {"id": 5, "name": "x"}


class TestExtraDecorators:
    def test_api_route_multiple_methods(self) -> None:
        class Ctrl(ClassRouter, prefix="/multi"):
            @api_route("/", methods=["GET", "POST"])
            def index(self, request: Request) -> dict[str, str]:
                return {"method": request.method}

        c = make_client(Ctrl)
        assert c.get("/multi/").json() == {"method": "GET"}
        assert c.post("/multi/").json() == {"method": "POST"}

    def test_api_route_defaults_to_get(self) -> None:
        class Ctrl(ClassRouter, prefix="/def"):
            @api_route("/")
            def index(self) -> dict[str, bool]:
                return {}

        c = make_client(Ctrl)
        assert c.get("/def/").status_code == 200
        assert c.post("/def/").status_code == 405

    def test_head_and_options(self) -> None:
        class Ctrl(ClassRouter, prefix="/ho"):
            @head("/")
            def h(self) -> None:
                return None

            @options("/")
            def o(self) -> dict[str, str]:
                return {"allow": "GET"}

        c = make_client(Ctrl)
        assert c.head("/ho/").status_code == 200
        assert c.options("/ho/").json() == {"allow": "GET"}

    def test_decorator_on_staticmethod_raises(self) -> None:
        with pytest.raises(TypeError, match="instance methods"):

            class Ctrl(ClassRouter):
                @get("/")
                @staticmethod
                def index() -> None:
                    return None


class TestOpenAPIExtras:
    def test_docstring_becomes_description(self) -> None:
        class Ctrl(ClassRouter, prefix="/docs"):
            @get("/")
            def index(self) -> dict[str, bool]:
                """Lists everything."""
                return {}

        op = _openapi(Ctrl)["paths"]["/docs/"]["get"]
        assert op["description"] == "Lists everything."
        assert op["summary"] == "Index"

    def test_hidden_self_param_not_in_schema(self) -> None:
        class Ctrl(ClassRouter, prefix="/hidden-self"):
            def __init__(self, q: str = "x") -> None:
                self.q = q

            @get("/")
            def index(self) -> dict[str, str]:
                return {"q": self.q}

        op = _openapi(Ctrl)["paths"]["/hidden-self/"]["get"]
        names = [p["name"] for p in op.get("parameters", [])]
        assert names == ["q"]

    def test_route_tags_merge_with_class_tags(self) -> None:
        class Ctrl(ClassRouter, prefix="/tags", tags=["class"]):
            @get("/", tags=["route"])
            def index(self) -> dict[str, bool]:
                return {}

        op = _openapi(Ctrl)["paths"]["/tags/"]["get"]
        assert op["tags"] == ["class", "route"]

    def test_route_level_responses(self) -> None:
        class Ctrl(ClassRouter, prefix="/resp"):
            @get("/", responses={404: {"description": "Missing"}})
            def index(self) -> dict[str, bool]:
                return {}

        op = _openapi(Ctrl)["paths"]["/resp/"]["get"]
        assert op["responses"]["404"]["description"] == "Missing"

    def test_extra_kwargs_passthrough(self) -> None:
        class Ctrl(ClassRouter, prefix="/txt"):
            @get("/", response_class=PlainTextResponse)
            def index(self) -> str:
                return "hello"

        r = make_client(Ctrl).get("/txt/")
        assert r.text == "hello"
        assert r.headers["content-type"].startswith("text/plain")

    def test_as_router_kwargs_passthrough(self) -> None:
        class Ctrl(ClassRouter, prefix="/arg"):
            @get("/")
            def index(self) -> str:
                return "plain"

        app = FastAPI()
        app.include_router(Ctrl.as_router(default_response_class=PlainTextResponse))
        r = TestClient(app).get("/arg/")
        assert r.text == "plain"

    def test_as_router_can_be_called_twice(self) -> None:
        class Ctrl(ClassRouter, prefix="/twice"):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {"ok": True}

        app = FastAPI()
        app.include_router(Ctrl.as_router(), prefix="/v1")
        app.include_router(Ctrl.as_router(), prefix="/v2")
        c = TestClient(app)
        assert c.get("/v1/twice/").status_code == 200
        assert c.get("/v2/twice/").status_code == 200


class TestMixins:
    def test_routes_from_multiple_bases(self) -> None:
        class ReadMixin(ClassRouter):
            @get("/read")
            def read(self) -> dict[str, str]:
                return {"op": "read"}

        class WriteMixin(ClassRouter):
            @post("/write")
            def write(self) -> dict[str, str]:
                return {"op": "write"}

        class Ctrl(ReadMixin, WriteMixin, prefix="/mix"):
            pass

        c = make_client(Ctrl)
        assert c.get("/mix/read").json() == {"op": "read"}
        assert c.post("/mix/write").json() == {"op": "write"}

    def test_left_base_wins(self) -> None:
        class A(ClassRouter):
            @get("/who")
            def who(self) -> dict[str, str]:
                return {"who": "A"}

        class B(ClassRouter):
            @get("/who")
            def who(self) -> dict[str, str]:
                return {"who": "B"}

        class Ctrl(A, B, prefix="/mro"):
            pass

        assert make_client(Ctrl).get("/mro/who").json() == {"who": "A"}


class TestErrors:
    def test_override_route_with_classmethod_raises(self) -> None:
        class Parent(ClassRouter, prefix="/err"):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {}

        class Child(Parent):
            @classmethod
            def index(cls) -> dict[str, bool]:
                return {}

        with pytest.raises(TypeError, match="regular instance method"):
            Child.as_router()

    def test_positional_only_param_raises(self) -> None:
        class Ctrl(ClassRouter, prefix="/posonly"):
            @get("/")
            def index(self, x: int, /) -> dict[str, int]:
                return {"x": x}

        with pytest.raises(TypeError, match="Positional-only"):
            Ctrl.as_router()

    def test_unresolvable_annotation_is_left_to_fastapi(self) -> None:
        from fastapi_class_router.core import _signature

        def fn(x: "DoesNotExist") -> None:  # type: ignore[name-defined]  # noqa: F821
            return None

        assert _signature(fn).parameters["x"].annotation == "DoesNotExist"
