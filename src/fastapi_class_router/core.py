"""
ClassRouter — CBV-style controller wrapper for FastAPI.

Supports:
  - ``@get`` / ``@post`` / ``@put`` / ``@delete`` / ``@patch`` / ``@head`` /
    ``@options`` / ``@trace`` / ``@api_route`` decorators on methods
  - Shared ``Depends`` in ``__init__`` (resolved per request)
  - ``prefix``, ``tags``, ``dependencies``, ``responses`` — passed straight to
    :class:`fastapi.APIRouter`
  - Auto-registration of decorated methods as endpoints, with inheritance
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Sequence
from enum import Enum
from typing import Any, TypeVar, cast

from fastapi import APIRouter, Depends, params

__all__ = [
    "ClassRouter",
    "ClassRouterMeta",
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

# ── Route metadata ────────────────────────────────────────────────────────────

_ROUTE_ATTR = "_route_meta"
#: Name of the hidden endpoint parameter that receives the controller instance.
_SELF_PARAM = "_class_router_self"

F = TypeVar("F", bound=Callable[..., Any])


class _Unset:
    """Sentinel: tells "argument not given" apart from an explicit ``None``."""

    def __repr__(self) -> str:
        return "<unset>"


_UNSET: Any = _Unset()

RouteDecorator = Callable[[F], F]


def _build_route_decorator(
    methods: list[str],
    path: str,
    *,
    response_model: Any = _UNSET,
    status_code: int | None = None,
    tags: list[str | Enum] | None = None,
    summary: str | None = None,
    description: str | None = None,
    response_description: str = "Successful Response",
    deprecated: bool | None = None,
    operation_id: str | None = None,
    include_in_schema: bool = True,
    dependencies: Sequence[params.Depends] | None = None,
    responses: dict[int | str, dict[str, Any]] | None = None,
    name: str | None = None,
    **extra_kwargs: Any,
) -> Callable[[F], F]:
    route_meta: dict[str, Any] = {
        "methods": [m.upper() for m in methods],
        "path": path,
        "response_model": response_model,
        "status_code": status_code,
        "tags": tags,
        "summary": summary,
        "description": description,
        "response_description": response_description,
        "deprecated": deprecated,
        "operation_id": operation_id,
        "include_in_schema": include_in_schema,
        "dependencies": list(dependencies) if dependencies else None,
        "responses": responses,
        "name": name,
        **extra_kwargs,
    }
    # Only forward ``response_model`` when it was given explicitly: when omitted,
    # FastAPI infers it from the return annotation; an explicit ``None``
    # disables response validation, exactly like in plain FastAPI.
    if response_model is _UNSET:
        route_meta.pop("response_model")

    def wrapper(fn: F) -> F:
        if isinstance(fn, (staticmethod, classmethod)):
            raise TypeError(
                "Route decorators must be applied to regular instance methods, "
                f"not to a {type(fn).__name__}."
            )
        setattr(fn, _ROUTE_ATTR, route_meta)
        return fn

    return wrapper


def _http(method: str) -> Callable[..., Callable[[F], F]]:
    """Factory that creates ``@get`` / ``@post`` / … decorators."""

    def decorator(path: str, **kwargs: Any) -> Callable[[F], F]:
        return _build_route_decorator([method], path, **kwargs)

    decorator.__name__ = method.lower()
    decorator.__qualname__ = method.lower()
    decorator.__doc__ = (
        f"Register the decorated method as a ``{method}`` endpoint.\n\n"
        "Accepts the same keyword arguments as ``APIRouter.add_api_route``."
    )
    return decorator


# Public decorators — use these inside your controller
get = _http("GET")
post = _http("POST")
put = _http("PUT")
delete = _http("DELETE")
patch = _http("PATCH")
head = _http("HEAD")
options = _http("OPTIONS")
trace = _http("TRACE")


def api_route(
    path: str, *, methods: Sequence[str] | None = None, **kwargs: Any
) -> Callable[[F], F]:
    """Register the decorated method for one or more HTTP methods at once.

    ``methods`` defaults to ``["GET"]``, just like ``APIRouter.api_route``.
    """
    return _build_route_decorator(list(methods or ["GET"]), path, **kwargs)


# ── ClassRouter metaclass ─────────────────────────────────────────────────────


class ClassRouterMeta(type):
    """
    Metaclass that collects all route-decorated methods and stores them in
    ``__routes_map__`` / ``__routes__`` so they can be registered later.
    """

    def __new__(
        mcs: type[ClassRouterMeta],
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        **kwargs: Any,
    ) -> ClassRouterMeta:
        routes_map: dict[str, dict[str, Any]] = {}

        # Inherit routes from base classes (left-most base wins, like the MRO)
        for base in reversed(bases):
            routes_map.update(getattr(base, "__routes_map__", {}))

        # Collect methods decorated with route metadata
        for attr_name, value in namespace.items():
            meta = getattr(value, _ROUTE_ATTR, None)
            if callable(value) and isinstance(meta, dict):
                routes_map[attr_name] = meta

        namespace["__routes_map__"] = routes_map
        namespace["__routes__"] = list(routes_map.items())

        # ``kwargs`` (prefix, tags, …) must be forwarded so that
        # ``__init_subclass__`` receives them.
        return super().__new__(mcs, name, bases, namespace, **kwargs)


# ── Base controller ───────────────────────────────────────────────────────────


class ClassRouter(metaclass=ClassRouterMeta):
    """
    Base class for controller-style routers.

    Usage
    -----
    class UserController(ClassRouter, prefix="/users", tags=["users"]):
        def __init__(self, db: Session = Depends(get_db)):
            self.db = db          # injected per request

        @get("/")
        async def list_users(self) -> list[UserSchema]:
            return self.db.query(User).all()

        @post("/", status_code=201)
        async def create_user(self, body: UserCreate) -> UserSchema:
            ...

    # Register with a FastAPI app:
    app.include_router(UserController.as_router())

    # Or attach to an existing APIRouter:
    parent_router = APIRouter(prefix="/api/v1")
    UserController.attach_to(parent_router)
    app.include_router(parent_router)
    """

    # Class-level router configuration — set via class keyword arguments
    __prefix__: str = ""
    __tags__: list[str | Enum] = []
    __dependencies__: Sequence[params.Depends] = []
    __responses__: dict[int | str, dict[str, Any]] = {}
    __routes_map__: dict[str, dict[str, Any]] = {}
    __routes__: list[tuple[str, dict[str, Any]]] = []

    def __init_subclass__(
        cls,
        prefix: str | None = None,
        tags: list[str | Enum] | None = None,
        dependencies: Sequence[params.Depends] | None = None,
        responses: dict[int | str, dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init_subclass__(**kwargs)
        if prefix is not None:
            if prefix and (not prefix.startswith("/") or prefix.endswith("/")):
                raise ValueError(
                    f"{cls.__name__}: prefix must start with '/' and must not "
                    f"end with '/', got {prefix!r}"
                )
            cls.__prefix__ = prefix
        if tags is not None:
            cls.__tags__ = list(tags)
        if dependencies is not None:
            cls.__dependencies__ = list(dependencies)
        if responses is not None:
            cls.__responses__ = dict(responses)

    # ── APIRouter builder ─────────────────────────────────────────────────────

    @classmethod
    def as_router(cls, **router_kwargs: Any) -> APIRouter:
        """Build and return a fully configured :class:`fastapi.APIRouter`.

        Extra keyword arguments are passed to the ``APIRouter`` constructor
        (e.g. ``default_response_class``, ``route_class``, ``callbacks``).
        """
        router = APIRouter(
            prefix=cls.__prefix__,
            tags=list(cls.__tags__) or None,
            dependencies=list(cls.__dependencies__) or None,
            responses=dict(cls.__responses__) or None,
            **router_kwargs,
        )
        cls._register_routes(router)
        return router

    @classmethod
    def attach_to(cls, router: APIRouter, **include_kwargs: Any) -> None:
        """Register this controller's routes onto an existing ``APIRouter``.

        Extra keyword arguments are passed to ``router.include_router``.
        """
        router.include_router(cls.as_router(), **include_kwargs)

    # ── Internal registration ─────────────────────────────────────────────────

    @classmethod
    def _register_routes(cls, router: APIRouter) -> None:
        for attr_name, meta in cls.__routes_map__.items():
            cls._bind_route(router, attr_name, meta)

    @classmethod
    def _bind_route(
        cls,
        router: APIRouter,
        attr_name: str,
        route_meta: dict[str, Any],
    ) -> None:
        # Resolve the implementation through the MRO, so a subclass can override
        # an inherited route's logic without re-applying the decorator, or
        # remove it entirely by setting the attribute to ``None``.
        impl = inspect.getattr_static(cls, attr_name, None)
        if impl is None:
            return
        if isinstance(impl, (staticmethod, classmethod)) or not callable(impl):
            raise TypeError(
                f"{cls.__name__}.{attr_name} is registered as a route and must be "
                "a regular instance method."
            )

        meta = dict(route_meta)
        methods = meta.pop("methods")
        path = meta.pop("path")
        meta = {k: v for k, v in meta.items() if v is not None or k == "response_model"}

        endpoint = _make_endpoint(cls, attr_name, impl)
        router.add_api_route(path, endpoint, methods=methods, **meta)


# ── Endpoint construction ─────────────────────────────────────────────────────


def _signature(fn: Callable[..., Any]) -> inspect.Signature:
    """Signature with string annotations resolved when possible."""
    try:
        return inspect.signature(fn, eval_str=True)
    except Exception:  # unresolved forward refs: let FastAPI try later
        return inspect.signature(fn)


def _keyword_params(
    sig: inspect.Signature, skip_first: bool
) -> list[inspect.Parameter]:
    """Return parameters as keyword-only, dropping ``self`` and ``*args``/``**kw``."""
    parameters = list(sig.parameters.values())
    if skip_first and parameters:
        parameters = parameters[1:]
    result = []
    for p in parameters:
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        if p.kind is p.POSITIONAL_ONLY:
            raise TypeError(
                f"Positional-only parameter {p.name!r} is not supported in "
                "controller methods or __init__."
            )
        result.append(p.replace(kind=p.KEYWORD_ONLY))
    return result


def _make_instance_factory(
    controller_cls: type[ClassRouter],
) -> Callable[..., ClassRouter]:
    """Dependency that builds the controller, resolving ``__init__`` deps."""
    init = controller_cls.__init__
    init_params = (
        [] if init is object.__init__ else _keyword_params(_signature(init), True)
    )

    def factory(**kwargs: Any) -> ClassRouter:
        return controller_cls(**kwargs)

    if init is not object.__init__:
        functools.update_wrapper(factory, init)
    factory.__name__ = f"{controller_cls.__name__}_factory"
    factory.__qualname__ = factory.__name__
    cast(Any, factory).__signature__ = inspect.Signature(init_params)
    return factory


def _make_endpoint(
    controller_cls: type[ClassRouter],
    attr_name: str,
    impl: Callable[..., Any],
) -> Callable[..., Any]:
    """
    Wrap a controller method so that FastAPI instantiates the controller
    (resolving ``__init__`` dependencies) and then calls the method on it.

    The controller instance is injected through a single hidden parameter, so
    ``__init__`` and method parameters can never clash with each other.
    """
    sig = _signature(impl)
    method_params = _keyword_params(sig, skip_first=True)
    self_param = inspect.Parameter(
        _SELF_PARAM,
        inspect.Parameter.KEYWORD_ONLY,
        default=Depends(_make_instance_factory(controller_cls)),
    )
    endpoint_sig = inspect.Signature(
        [self_param, *method_params], return_annotation=sig.return_annotation
    )

    endpoint: Callable[..., Any]
    if inspect.iscoroutinefunction(impl):

        async def async_endpoint(**kwargs: Any) -> Any:
            instance = kwargs.pop(_SELF_PARAM)
            return await getattr(instance, attr_name)(**kwargs)

        endpoint = async_endpoint
    else:

        def sync_endpoint(**kwargs: Any) -> Any:
            instance = kwargs.pop(_SELF_PARAM)
            return getattr(instance, attr_name)(**kwargs)

        endpoint = sync_endpoint

    functools.update_wrapper(endpoint, impl)
    cast(Any, endpoint).__signature__ = endpoint_sig
    return endpoint
