"""The API serves the built web app at / (one process, one port) and keeps /api for itself."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.web import web_dist_from_env

INDEX = "<!doctype html><title>Hikma</title><div id=root></div>"


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-abc123.js").write_text("console.log('hikma')", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    (tmp_path.parent / "secret.txt").write_text("not for the web", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(fake_engine, dist):
    with TestClient(create_app(fake_engine, web_dist=dist)) as c:
        yield c


def test_root_and_app_routes_get_the_index(client):
    for path in ["/", "/compare", "/documents/7", "/evaluation?scope=all", "/how-it-works"]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.text == INDEX
        assert response.headers["cache-control"] == "no-cache"


def test_files_are_served_and_hashed_assets_cached_for_a_year(client):
    asset = client.get("/assets/index-abc123.js")
    assert asset.status_code == 200 and "hikma" in asset.text
    assert "immutable" in asset.headers["cache-control"]
    icon = client.get("/favicon.svg")
    assert icon.status_code == 200 and icon.headers["cache-control"] == "no-cache"


def test_missing_files_are_404_not_html(client):
    response = client.get("/assets/index-old999.js")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found."}


def test_api_routes_still_win(client):
    assert client.get("/api/health").json()["status"] == "ready"
    assert client.get("/api/docs").status_code == 200
    unknown = client.get("/api/nothing-here")
    assert unknown.status_code == 404 and "detail" in unknown.json()


def test_no_escape_from_the_dist_folder(client):
    for path in ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"]:
        response = client.get(path)
        assert "not for the web" not in response.text, path


def test_head_requests_work(client):
    assert client.head("/").status_code == 200


def test_without_a_build_the_root_points_to_the_docs(fake_engine):
    with TestClient(create_app(fake_engine, web_dist=None)) as c:
        body = c.get("/").json()
        assert body["docs"] == "/api/docs" and "npm run build" in body["detail"]
        assert c.get("/compare").status_code == 404


def test_web_dist_from_env(monkeypatch, dist, tmp_path_factory):
    monkeypatch.setenv("WEB_DIST", str(dist))
    assert web_dist_from_env() == dist
    monkeypatch.setenv("WEB_DIST", "")
    assert web_dist_from_env() is None                       # empty turns the web app off
    monkeypatch.setenv("WEB_DIST", str(tmp_path_factory.mktemp("empty")))
    assert web_dist_from_env() is None                       # no index.html: not a build
