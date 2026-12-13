"""App factory: wires config, database migration, static files, routers and error pages."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import ROOT_DIR, settings
from .db import db
from .routes import admin, api, partners, public
from .services import analytics, indexnow
from .web import render

log = logging.getLogger("fichua")

if settings.is_production and db.dialect == "sqlite":
    log.warning("DATABASE_URL not set: using ephemeral SQLite in /tmp. Data will not persist.")


def _wants_json(request: Request) -> bool:
    return request.url.path.startswith("/api/")


def _error_page(request: Request, status: int, detail, headers=None):
    """People get a friendly page; the JSON API keeps JSON errors."""
    if _wants_json(request):
        return JSONResponse({"detail": detail}, status_code=status, headers=headers)
    template = "pages/not_found.html" if status == 404 else "pages/error.html"
    return render(request, template, status_code=status, code=status)


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, docs_url="/api/docs",
                  redoc_url=None, openapi_url="/api/openapi.json")
    # On Vercel, /static is served by the CDN straight from public/; this mount is for local dev.
    app.mount("/static", StaticFiles(directory=ROOT_DIR / "public" / "static", check_dir=False),
              name="static")
    app.include_router(public.router)
    app.include_router(partners.router)
    app.include_router(admin.router)
    app.include_router(api.router)

    @app.middleware("http")
    async def private_addresses(request: Request, call_next):
        """Booking links carry private keys (?t=…). A page where analytics doesn't run passes on only the site's address
        as the previous page, even to our own pages, so a key never reaches the next page or Google Analytics there."""
        response = await call_next(request)
        if not analytics.counts(request.url.path):
            response.headers.setdefault("Referrer-Policy", "strict-origin")
        return response

    @app.middleware("http")
    async def one_address(request: Request, call_next):
        """An address ending in a slash moves for good to the one without (/stays/ to /stays, 10 Dec 2026), so search
        engines keep one address per page; Starlette's own move is temporary (307). The new address is absolute, on
        this site, so a path like //elsewhere/ can't send anyone off it."""
        path = request.url.path
        if path != "/" and path.endswith("/"):
            return RedirectResponse(str(request.url.replace(path="/" + path.strip("/"))), status_code=308)
        return await call_next(request)

    @app.middleware("http")
    async def tell_search_engines(request: Request, call_next):
        """Once the team or a host has changed something, IndexNow hears which public pages are new, changed or gone,
        so Bing reads them within minutes (13 Dec 2026; services/indexnow.py, on the live site only). The change is
        saved before this runs; it costs a query when nothing public moved."""
        response = await call_next(request)
        if (request.method == "POST" and response.status_code < 400 and indexnow.enabled()
                and request.url.path.startswith(("/admin/", "/partners/"))):
            await run_in_threadpool(indexnow.sync)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return _error_page(request, exc.status_code, exc.detail, getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, exc: RequestValidationError):
        return _error_page(request, 400 if not _wants_json(request) else 422, exc.errors())

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _error_page(request, 500, "Internal Server Error")

    return app


app = create_app()
