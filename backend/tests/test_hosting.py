from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.database import Base, make_engine, run_migrations
from app.spa import resolve_spa
import app.models  # noqa: F401


def test_migration_matches_models(tmp_path):
    url = "sqlite:///" + (tmp_path / "migrate.db").as_posix()
    run_migrations(url)
    engine = make_engine(url)
    live = inspect(engine)
    for table in Base.metadata.sorted_tables:
        columns = {column["name"] for column in live.get_columns(table.name)}
        assert columns == {column.name for column in table.columns}
    engine.dispose()


def test_resolve_spa_rules(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>CaterPro</title>", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg></svg>", encoding="utf-8")
    kind, path = resolve_spa(dist, "catalog")
    assert kind == "index"
    assert path is not None and path.name == "index.html"
    kind, path = resolve_spa(dist, "favicon.svg")
    assert kind == "file"
    kind, missing = resolve_spa(dist, "missing.png")
    assert kind == "missing" and missing is None
    kind, missing = resolve_spa(dist, "api/health")
    assert kind == "api" and missing is None
    kind, missing = resolve_spa(dist, "../secrets.txt")
    assert kind == "missing" and missing is None


def test_spa_does_not_replace_api(client, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>CaterPro</title>menu", encoding="utf-8")
    (dist / "app.js").write_text("console.log('caterpro')", encoding="utf-8")
    monkeypatch.setattr("app.spa.frontend_dist", lambda: dist)

    page = client.get("/catalog")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    assert "CaterPro" in page.text

    script = client.get("/app.js")
    assert script.status_code == 200
    assert "caterpro" in script.text

    missing = client.get("/photo.png")
    assert missing.status_code == 404
    assert "CaterPro" not in missing.text

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    unknown = client.get("/api/does-not-exist")
    assert unknown.status_code == 404
    assert "CaterPro" not in unknown.text
