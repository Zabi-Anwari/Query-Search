"""Serve the built web app (``frontend/dist``) from the API process.

With the web app built (``npm run build``), one ``uvicorn`` process serves the
site at ``/`` and the REST API at ``/api``: one port, one service to deploy, and
no CORS. The React app handles its own routes (``/compare``, ``/documents/7``,
...), so any path that is not a file gets ``index.html``.

``WEB_DIST`` chooses the folder; empty turns the web app off. By default the
app looks for ``frontend/dist`` next to ``backend``.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

log = logging.getLogger("library_search.api")

DEFAULT_WEB_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

# Vite puts a content hash in every file name under assets/, so those never change.
IMMUTABLE = {"Cache-Control": "public, max-age=31536000, immutable"}
REVALIDATE = {"Cache-Control": "no-cache"}


def web_dist_from_env() -> Path | None:
    """The folder named by ``WEB_DIST`` (or the default), if it holds a built app."""
    raw = os.environ.get("WEB_DIST")
    if raw is not None and not raw.strip():
        return None
    path = Path(raw) if raw is not None else DEFAULT_WEB_DIST
    return path if (path / "index.html").is_file() else None


def mount_web_app(app: FastAPI, dist: Path | None) -> None:
    """Add the catch-all route. Call it after the API routes, which take precedence."""
    if dist is None:
        log.info("No built web app found: the API runs alone. Build it with `npm run build` in frontend.")

        @app.get("/", include_in_schema=False)
        async def root() -> dict[str, str]:
            return {
                "detail": "This is the search API. The web app is not built: run `npm run build` in frontend.",
                "docs": "/api/docs",
            }

        return

    dist = dist.resolve()
    index = dist / "index.html"
    assets = dist / "assets"
    log.info("Serving the web app from %s", dist)

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def web(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found.")
        if path:
            file = (dist / path).resolve()
            if not file.is_relative_to(dist):
                raise HTTPException(status_code=404, detail="Not found.")
            if file.is_file():
                return FileResponse(file, headers=IMMUTABLE if file.parent == assets else REVALIDATE)
            if "." in file.name:  # a missing file (old asset, typo): never answer it with HTML
                raise HTTPException(status_code=404, detail="Not found.")
        return FileResponse(index, headers=REVALIDATE)
