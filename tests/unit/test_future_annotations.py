"""
Controllers defined in a module that uses ``from __future__ import annotations``
(all annotations are strings) must work the same way.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from pydantic import BaseModel

from fastapi_class_router import ClassRouter, get, post
from tests.unit.conftest import make_client


class Payload(BaseModel):
    name: str


class Public(BaseModel):
    id: int


def get_user() -> str:
    return "alice"


class FutureCtrl(ClassRouter, prefix="/future"):
    def __init__(self, user: Annotated[str, Depends(get_user)]) -> None:
        self.user = user

    @post("/")
    def create(self, body: Payload) -> dict[str, str]:
        return {"name": body.name, "user": self.user}

    @get("/public")
    def public(self) -> Public:
        return {"id": 1, "secret": "x"}  # type: ignore[return-value]


def test_body_with_string_annotations() -> None:
    r = make_client(FutureCtrl).post("/future/", json={"name": "n"})
    assert r.status_code == 200
    assert r.json() == {"name": "n", "user": "alice"}


def test_return_annotation_string() -> None:
    assert make_client(FutureCtrl).get("/future/public").json() == {"id": 1}
