"""
fastapi-class-router
~~~~~~~~~~~~~~~~~~~~
Class-based views (CBV) / controllers for FastAPI.
"""

from importlib.metadata import PackageNotFoundError, version

from fastapi_class_router.core import (
    ClassRouter,
    ClassRouterMeta,
    api_route,
    delete,
    get,
    head,
    options,
    patch,
    post,
    put,
    trace,
)

try:
    __version__ = version("fastapi-class-router")
except PackageNotFoundError:  # pragma: no cover - running from a source tree
    __version__ = "0.0.0"

__all__ = [
    "ClassRouter",
    "ClassRouterMeta",
    "__version__",
    "api_route",
    "delete",
    "get",
    "head",
    "options",
    "patch",
    "post",
    "put",
    "trace",
]
