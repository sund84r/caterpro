"""Serve the built React app from the same origin as the API."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.config import BACKEND_ROOT


def frontend_dist() -> Path:
    return BACKEND_ROOT.parent / "frontend" / "dist"


# Browsers refuse an installable icon when these types are missing or guessed wrong.
_MEDIA_TYPES = {
    ".webmanifest": "application/manifest+json",
    ".ico": "image/vnd.microsoft.icon",
    ".svg": "image/svg+xml",
}


def resolve_spa(dist: Path, full_path: str) -> tuple[str, Path | None]:
    """Decide what a browser path should receive.

    ``api`` and ``missing`` mean a 404. ``file`` is a built asset. ``index`` is the
    client-route fallback. Paths under ``/api`` are never the fallback.
    """
    cleaned = full_path.strip().lstrip("/")
    if cleaned == "api" or cleaned.startswith("api/"):
        return "api", None
    if not dist.is_dir():
        return "missing", None
    root = dist.resolve()
    if cleaned:
        candidate = (dist / cleaned).resolve()
        if candidate != root and root not in candidate.parents:
            return "missing", None
        if candidate.is_file():
            return "file", candidate
        if Path(cleaned).suffix:
            return "missing", None
    index = dist / "index.html"
    if index.is_file():
        return "index", index
    return "missing", None


def register_spa(app: FastAPI) -> None:
    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str = ""):
        kind, path = resolve_spa(frontend_dist(), full_path)
        if path is None:
            raise HTTPException(status_code=404, detail="Not Found")
        headers = {"Cache-Control": "no-cache"} if kind == "index" or path.name == "sw.js" else None
        media_type = "application/javascript" if path.name == "sw.js" else _MEDIA_TYPES.get(path.suffix.lower())
        return FileResponse(path, media_type=media_type, headers=headers)
