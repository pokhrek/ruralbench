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


def test_ask_limits(monkeypatch):
    from fastapi.testclient import TestClient
    import rb.admin.app as a
    from rb.qa import QA
    qa = QA("http://example.invalid", "")
    qa.load(hosp=[{"facility_id": "450001", "name": "TEST HOSPITAL", "city": "LUBBOCK", "county": "LUBBOCK",
                   "hospital_type": "Acute Care Hospitals", "rural_urban": "Urban", "overall_rating": "4"}],
            drg=[{"facility_id": "450001", "drg_code": "291", "drg_desc": "HEART FAILURE AND SHOCK WITH MCC",
                  "discharges": "20", "avg_medicare_payment": "9000", "avg_total_payment": "9500", "avg_charges": "40000",
                  "tx_median_medicare_payment": "9800"}])
    monkeypatch.setattr(a, "_qa", qa)
    c = TestClient(a.app)
    assert c.post("/ask/api/", json={"q": "heart failure in Lubbock"}).status_code == 503  # no key
    h, d = qa.retrieve("cheapest heart failure care near Lubbock")
    assert [x["facility_id"] for x in h] == ["450001"] and d[0]["drg_code"] == "291"
    qa.api_key = "k"
    monkeypatch.setattr(QA, "ask", lambda self, q: "answer /hospital/450001")
    monkeypatch.setattr("rb.qa.PER_IP_HOUR", 2)
    ok = [c.post("/ask/api/", json={"q": "heart failure in Lubbock"}, headers={"X-Forwarded-For": "1.2.3.4"}).status_code
          for _ in range(3)]
    assert ok == [200, 200, 429]
    assert c.post("/ask/api/", json={"q": "hi"}).status_code == 400
