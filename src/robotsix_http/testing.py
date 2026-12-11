"""Shared FastAPI test-client bootstrap for robotsix services.

This module wires the canonical service bootstrap — :func:`register_exception_handlers`
plus :func:`create_health_router` — into a ready-to-use app / test client, so
web-service repos stop hand-rolling their own per-file ``TestClient`` /
``httpx.AsyncClient`` construction.

Two client flavours are offered:

* :func:`create_async_test_client` — the **primary** variant.  It wraps the app
  in :class:`httpx.ASGITransport` and returns an :class:`httpx.AsyncClient`.
  This matches the library's own ``tests/core/test_health_probes.py`` style and
  exercises the ASGI app (including the exception handlers) without going
  through a real socket, so it works in any async test loop.
* :func:`create_test_client` — a thin wrapper over
  :class:`fastapi.testclient.TestClient` (``httpx``-backed) for consumers that
  prefer the synchronous client.

Like :mod:`robotsix_http.fastapi`, this module is re-exported lazily from the
package root and requires the ``fastapi`` extra.  Importing :mod:`robotsix_http`
alone stays fastapi-free.

.. note::

    The returned clients hold resources.  Close them explicitly — with
    ``async with`` for :func:`create_async_test_client` and ``with`` for
    :func:`create_test_client` — to avoid leaking connections / tasks.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robotsix_http.fastapi import create_health_router, register_exception_handlers

__all__ = ["create_test_app", "create_async_test_client", "create_test_client"]  # noqa: RUF022


def create_test_app(**health_kwargs: Any) -> FastAPI:
    """Build a fully-bootstrapped :class:`~fastapi.FastAPI` app for tests.

    Constructs a fresh :class:`~fastapi.FastAPI`, wires the standard exception
    handler suite via :func:`register_exception_handlers`, and mounts the
    health router via ``include_router(create_health_router(**health_kwargs))``.
    *health_kwargs* are forwarded verbatim to
    :func:`~robotsix_http.fastapi.create_health_router`, so ``path``, ``checks``,
    ``state``, ``check_timeout_s``, etc. all work.
    """
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(create_health_router(**health_kwargs))
    return app


def create_async_test_client(
    *,
    base_url: str = "http://test",
    **health_kwargs: Any,
) -> httpx.AsyncClient:
    """Return an :class:`httpx.AsyncClient` over an ASGI-transported test app.

    The client talks to :func:`create_test_app` through :class:`httpx.ASGITransport`
    (no sockets), with the exception handlers reachable through the transport.
    Close it with ``async with``.
    """
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_test_app(**health_kwargs)),
        base_url=base_url,
    )


def create_test_client(**health_kwargs: Any) -> TestClient:
    """Return a synchronous :class:`fastapi.testclient.TestClient` test app.

    Wraps :func:`create_test_app` in :class:`fastapi.testclient.TestClient` for
    consumers that prefer the sync client.  Close it with ``with``.
    """
    return TestClient(create_test_app(**health_kwargs))
