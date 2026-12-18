"""ADM checks with a fake sign-in: allowlisted account gets in, others get 403, a second start is refused."""
from fastapi.testclient import TestClient

import rb.admin.app as admin


def client(tmp_path, monkeypatch):
    admin.settings.local_dir = tmp_path
    admin.settings.admin_allowlist = ["owner@example.com"]
    admin.app.state.verify = lambda tok: {"email": tok, "email_verified": True}
    started = []
    admin.app.state.start_job = lambda *a: started.append(a)
    return TestClient(admin.app), started


def test_allowlist(tmp_path, monkeypatch):
    c, _ = client(tmp_path, monkeypatch)
    assert c.get("/admin/api/runs").status_code == 403
    assert c.get("/admin/api/runs", headers={"Authorization": "Bearer stranger@example.com"}).status_code == 403
    assert c.get("/admin/api/runs", headers={"Authorization": "Bearer owner@example.com"}).status_code == 200


def test_start_and_lock(tmp_path, monkeypatch):
    c, started = client(tmp_path, monkeypatch)
    h = {"Authorization": "Bearer owner@example.com"}
    r = c.post("/admin/api/runs", json={"mode": "refresh"}, headers=h)
    assert r.status_code == 200 and r.json()["run_id"]
    assert len(started) == 1
    r2 = c.post("/admin/api/runs", json={"mode": "refresh"}, headers=h)
    assert r2.status_code == 409


def test_page_noindex(tmp_path, monkeypatch):
    c, _ = client(tmp_path, monkeypatch)
    r = c.get("/admin")
    assert r.status_code == 200 and "noindex" in r.text and r.headers["X-Robots-Tag"].startswith("noindex")
