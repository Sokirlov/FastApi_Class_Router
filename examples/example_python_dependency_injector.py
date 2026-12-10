"""
fastapi-class-router + python-dependency-injector.

https://python-dependency-injector.ets-labs.org/

Install extra packages first:

    pip install fastapi-class-router dependency-injector uvicorn

Run with:

    uvicorn example_python_dependency_injector:app --reload
"""

from typing import Any

import uvicorn
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel

from fastapi_class_router import ClassRouter, delete, get, post

# ── Schemas ───────────────────────────────────────────────────────────────────


class UserOut(BaseModel):
    id: int
    name: str
    email: str


class UserCreate(BaseModel):
    name: str
    email: str


# ── Services ──────────────────────────────────────────────────────────────────


class UserRepository:
    def __init__(self) -> None:
        self._db: dict[int, dict[str, Any]] = {
            1: {"id": 1, "name": "Alice", "email": "alice@example.com"},
            2: {"id": 2, "name": "Bob", "email": "bob@example.com"},
        }

    def all(self) -> list[dict[str, Any]]:
        return list(self._db.values())

    def get(self, user_id: int) -> dict[str, Any] | None:
        return self._db.get(user_id)

    def add(self, data: dict[str, Any]) -> dict[str, Any]:
        new_id = max(self._db, default=0) + 1
        user = {"id": new_id, **data}
        self._db[new_id] = user
        return user

    def remove(self, user_id: int) -> bool:
        return self._db.pop(user_id, None) is not None


# ── Container ─────────────────────────────────────────────────────────────────


class Container(containers.DeclarativeContainer):
    wiring_config = containers.WiringConfiguration(modules=[__name__])

    user_repository = providers.Singleton(UserRepository)


# ── Controller ────────────────────────────────────────────────────────────────


class UserController(ClassRouter, prefix="/users", tags=["Users"]):
    """Services are provided by the container and injected into ``__init__``."""

    @inject
    def __init__(
        self,
        repo: UserRepository = Depends(Provide[Container.user_repository]),
    ) -> None:
        self.repo = repo

    @get("/", response_model=list[UserOut])
    async def list_users(self) -> list[dict[str, Any]]:
        return self.repo.all()

    @get("/{user_id}", response_model=UserOut)
    async def get_user(self, user_id: int) -> dict[str, Any]:
        user = self.repo.get(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    @post("/", response_model=UserOut, status_code=status.HTTP_201_CREATED)
    async def create_user(self, body: UserCreate) -> dict[str, Any]:
        return self.repo.add(body.model_dump())

    @delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_user(self, user_id: int) -> None:
        if not self.repo.remove(user_id):
            raise HTTPException(status_code=404, detail="User not found")


# ── App ───────────────────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    container = Container()  # wires this module (see ``wiring_config``)
    application = FastAPI(title="fastapi-class-router + dependency-injector")
    application.state.container = container
    application.include_router(UserController.as_router())
    return application


app = create_app()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
