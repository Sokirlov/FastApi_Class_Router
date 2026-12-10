"""
Regression tests for bugs fixed in 0.2.0.

Each test class documents one bug that existed in 0.1.3 / 0.1.4.
"""

from typing import Any

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from fastapi_class_router import ClassRouter, get
from tests.unit.conftest import make_client


def _openapi(*controllers: type[ClassRouter]) -> dict[str, Any]:
    app = FastAPI()
    for ctrl in controllers:
        app.include_router(ctrl.as_router())
    result: dict[str, Any] = TestClient(app).get("/openapi.json").json()
    return result


class Public(BaseModel):
    id: int


class TestClassKwargsAreApplied:
    """Bug: the metaclass did not forward class kwargs to ``__init_subclass__``,
    so ``prefix``, ``tags``, ``dependencies`` and ``responses`` were ignored."""

    def test_class_attributes_are_set(self) -> None:
        def guard() -> None:
            return None

        class Ctrl(
            ClassRouter,
            prefix="/p",
            tags=["t"],
            dependencies=[Depends(guard)],
            responses={418: {"description": "Teapot"}},
        ):
            pass

        assert Ctrl.__prefix__ == "/p"
        assert Ctrl.__tags__ == ["t"]
        assert len(Ctrl.__dependencies__) == 1
        assert Ctrl.__responses__ == {418: {"description": "Teapot"}}

    def test_router_uses_prefix(self) -> None:
        class Ctrl(ClassRouter, prefix="/prefixed"):
            @get("/x")
            def x(self) -> dict[str, bool]:
                return {"ok": True}

        router = Ctrl.as_router()
        assert router.prefix == "/prefixed"
        c = make_client(Ctrl)
        assert c.get("/prefixed/x").status_code == 200
        assert c.get("/x").status_code == 404

    def test_class_responses_in_openapi(self) -> None:
        class Ctrl(ClassRouter, prefix="/r", responses={418: {"description": "Tea"}}):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {}

        op = _openapi(Ctrl)["paths"]["/r/"]["get"]
        assert op["responses"]["418"]["description"] == "Tea"

    def test_class_dependency_can_reject(self) -> None:
        from fastapi import HTTPException

        def deny() -> None:
            raise HTTPException(status_code=403)

        class Ctrl(ClassRouter, prefix="/deny", dependencies=[Depends(deny)]):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {}

        assert make_client(Ctrl).get("/deny/").status_code == 403

    def test_child_inherits_prefix_and_tags(self) -> None:
        class Parent(ClassRouter, prefix="/parent", tags=["parent"]):
            @get("/")
            def index(self) -> dict[str, str]:
                return {"ok": "yes"}

        class Child(Parent):
            pass

        assert Child.__prefix__ == "/parent"
        assert Child.__tags__ == ["parent"]
        assert make_client(Child).get("/parent/").status_code == 200

    def test_child_can_reset_prefix(self) -> None:
        class Parent(ClassRouter, prefix="/parent"):
            @get("/root")
            def index(self) -> dict[str, str]:
                return {}

        class Child(Parent, prefix=""):
            pass

        assert make_client(Child).get("/root").status_code == 200

    @pytest.mark.parametrize("bad", ["no-slash", "/trailing/"])
    def test_invalid_prefix_raises(self, bad: str) -> None:
        with pytest.raises(ValueError, match="prefix"):

            class Bad(ClassRouter, prefix=bad):
                pass


class TestControllerWithoutInit:
    """Bug: without ``__init__`` the ``*args`` / ``**kwargs`` of
    ``object.__init__`` became required query parameters (422 on every call)."""

    def test_no_init(self) -> None:
        class Ctrl(ClassRouter, prefix="/noinit"):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {"ok": True}

        r = make_client(Ctrl).get("/noinit/")
        assert r.status_code == 200
        assert r.json() == {"ok": True}

    def test_no_extra_query_params_in_openapi(self) -> None:
        class Ctrl(ClassRouter, prefix="/noinit2"):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {}

        op = _openapi(Ctrl)["paths"]["/noinit2/"]["get"]
        assert "parameters" not in op


class TestParameterNameClash:
    """Bug: a method parameter with the same name as an ``__init__`` parameter
    raised ``ValueError: duplicate parameter name`` at registration."""

    def test_same_name_in_init_and_method(self) -> None:
        def dep() -> int:
            return 1

        class Ctrl(ClassRouter, prefix="/clash"):
            def __init__(self, value: int = Depends(dep)) -> None:
                self.value = value

            @get("/")
            def index(self, value: int = 5) -> dict[str, int]:
                return {"init": self.value, "query": value}

        c = make_client(Ctrl)
        assert c.get("/clash/?value=7").json() == {"init": 1, "query": 7}
        assert c.get("/clash/").json() == {"init": 1, "query": 5}


class TestReturnAnnotation:
    """Bug: the generated endpoint dropped the return annotation, so FastAPI
    could not use it as ``response_model`` and extra fields leaked."""

    def test_return_annotation_filters_response(self) -> None:
        class Ctrl(ClassRouter, prefix="/ret"):
            @get("/")
            def index(self) -> Public:
                return {"id": 1, "password": "secret"}  # type: ignore[return-value]

        assert make_client(Ctrl).get("/ret/").json() == {"id": 1}

    def test_return_annotation_in_openapi(self) -> None:
        class Ctrl(ClassRouter, prefix="/ret2"):
            @get("/")
            def index(self) -> Public:
                return Public(id=1)

        op = _openapi(Ctrl)["paths"]["/ret2/"]["get"]
        schema = op["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/Public")

    def test_explicit_response_model_wins(self) -> None:
        class Ctrl(ClassRouter, prefix="/ret3"):
            @get("/", response_model=Public)
            def index(self) -> dict[str, Any]:
                return {"id": 3, "password": "secret"}

        assert make_client(Ctrl).get("/ret3/").json() == {"id": 3}

    def test_response_model_none_disables_filtering(self) -> None:
        class Ctrl(ClassRouter, prefix="/ret4"):
            @get("/", response_model=None)
            def index(self) -> Public:
                return {"id": 4, "extra": True}  # type: ignore[return-value]

        assert make_client(Ctrl).get("/ret4/").json() == {"id": 4, "extra": True}


class TestOverrideWithoutDecorator:
    """Bug: overriding an inherited route method without re-applying the
    decorator silently kept serving the parent's implementation."""

    def test_child_implementation_is_used(self) -> None:
        class Parent(ClassRouter, prefix="/ov"):
            @get("/")
            def index(self) -> dict[str, str]:
                return {"from": "parent"}

        class Child(Parent):
            def index(self) -> dict[str, str]:
                return {"from": "child"}

        assert make_client(Child).get("/ov/").json() == {"from": "child"}
        assert make_client(Parent).get("/ov/").json() == {"from": "parent"}

    def test_child_can_call_super(self) -> None:
        class Parent(ClassRouter, prefix="/sup"):
            @get("/")
            def index(self) -> dict[str, str]:
                return {"from": "parent"}

        class Child(Parent):
            def index(self) -> dict[str, str]:
                data = super().index()
                data["child"] = "yes"
                return data

        assert make_client(Child).get("/sup/").json() == {
            "from": "parent",
            "child": "yes",
        }

    def test_route_removed_with_none(self) -> None:
        class Parent(ClassRouter, prefix="/rm"):
            @get("/a")
            def a(self) -> dict[str, str]:
                return {}

            @get("/b")
            def b(self) -> dict[str, str]:
                return {}

        class Child(Parent):
            b = None  # type: ignore[assignment]

        c = make_client(Child)
        assert c.get("/rm/a").status_code == 200
        assert c.get("/rm/b").status_code == 404


class TestAttachTo:
    def test_attach_to_with_include_kwargs(self) -> None:
        class Ctrl(ClassRouter, prefix="/att"):
            @get("/")
            def index(self) -> dict[str, bool]:
                return {"ok": True}

        parent = APIRouter()
        Ctrl.attach_to(parent, prefix="/v2")
        app = FastAPI()
        app.include_router(parent)
        assert TestClient(app).get("/v2/att/").status_code == 200
