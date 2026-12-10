"""Smoke tests: the example apps in ``examples/`` must keep working."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pydantic
import pytest
from fastapi.testclient import TestClient

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["example", "example_python_dependency_injector"])
@pytest.mark.skipif(
    pydantic.VERSION.startswith("1."), reason="examples use the Pydantic v2 API"
)
def test_example_crud(name: str) -> None:
    if name == "example_python_dependency_injector":
        pytest.importorskip("dependency_injector")
    client = TestClient(_load(name).app)

    assert client.get("/users/").status_code == 200
    assert client.get("/users/1").json()["name"] == "Alice"
    created = client.post("/users/", json={"name": "Carol", "email": "c@x.io"})
    assert created.status_code == 201
    assert client.delete("/users/2").status_code == 204
    assert client.get("/users/2").status_code == 404
