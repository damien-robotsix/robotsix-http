"""Tests for robotsix_http.testing (shared test-client bootstrap).

Exercises the factories and the ASGI round-trip through
``httpx.ASGITransport``, plus the lazy package-level re-export.
"""

from __future__ import annotations

import warnings
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.exceptions import StarletteDeprecationWarning

from robotsix_http.client import ExternalHTTPError
from robotsix_http.fastapi import DomainError

# ``fastapi.testclient`` is deprecated in favour of ``httpx2`` in newer
# starlette releases and emits a warning on import; the project runs with
# ``filterwarnings = ["error"]``, so silence that specific deprecation here.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", StarletteDeprecationWarning)
    from fastapi.testclient import TestClient

    from robotsix_http.testing import (
        create_async_test_client,
        create_test_app,
        create_test_client,
    )


# ---------------------------------------------------------------------------
# create_test_app
# ---------------------------------------------------------------------------


def test_all_exports() -> None:
    from robotsix_http.testing import __all__

    assert __all__ == ["create_test_app", "create_async_test_client", "create_test_client"]


def _route_paths(routes: list[Any]) -> set[str]:
    """Collect route paths, recursing into nested/mounted routers."""
    out: set[str] = set()
    for route in routes:
        path = getattr(route, "path", None)
        if path:
            out.add(path)
        nested = getattr(route, "routes", None)
        if nested:
            out |= _route_paths(nested)
        original = getattr(route, "original_router", None)
        if original is not None:
            out |= _route_paths(original.routes)
    return out


def test_create_test_app_returns_fastapi() -> None:
    app = create_test_app()
    assert isinstance(app, FastAPI)


def test_create_test_app_wires_exception_handlers() -> None:
    app = create_test_app()
    assert {
        RequestValidationError,
        StarletteHTTPException,
        DomainError,
        ExternalHTTPError,
        Exception,
    } <= set(app.exception_handlers)


def test_create_test_app_mounts_health_route() -> None:
    app = create_test_app()
    assert "/health" in _route_paths(app.routes)


def test_create_test_app_custom_health_path() -> None:
    app = create_test_app(path="/healthz")
    assert "/healthz" in _route_paths(app.routes)


def test_create_test_app_mounts_readiness_for_checks() -> None:
    async def _boom() -> None:
        raise RuntimeError("db down")

    app = create_test_app(checks={"db": _boom})
    assert "/health/ready" in _route_paths(app.routes)


# ---------------------------------------------------------------------------
# create_async_test_client
# ---------------------------------------------------------------------------


async def test_async_client_health() -> None:
    async with create_async_test_client() as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_async_client_404_envelope() -> None:
    async with create_async_test_client() as client:
        resp = await client.get("/does-not-exist")
    assert resp.status_code == 404
    assert resp.json() == {"error": {"code": "http_error", "detail": "Not Found"}}


async def test_async_client_health_kwargs() -> None:
    async with create_async_test_client(path="/healthz") as client:
        resp = await client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_async_client_is_httpx_async_client() -> None:
    client = create_async_test_client()
    assert isinstance(client, httpx.AsyncClient)
    await client.aclose()


# ---------------------------------------------------------------------------
# create_test_client
# ---------------------------------------------------------------------------


def test_test_client_health() -> None:
    with create_test_client() as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_test_client_404_envelope() -> None:
    with create_test_client() as client:
        resp = client.get("/missing")
    assert resp.status_code == 404
    assert resp.json() == {"error": {"code": "http_error", "detail": "Not Found"}}


def test_test_client_is_testclient() -> None:
    client = create_test_client()
    assert isinstance(client, TestClient)
    client.close()


# ---------------------------------------------------------------------------
# lazy package-level re-export
# ---------------------------------------------------------------------------


def test_testing_lazily_re_exported_from_package() -> None:
    import robotsix_http

    assert "testing" in dir(robotsix_http)
    assert robotsix_http.testing is __import__("robotsix_http.testing", fromlist=[""])
    assert not hasattr(robotsix_http, "no_such_attribute")


def test_testing_from_import() -> None:
    from robotsix_http import testing

    assert callable(testing.create_test_app)
    assert callable(testing.create_async_test_client)
    assert callable(testing.create_test_client)
