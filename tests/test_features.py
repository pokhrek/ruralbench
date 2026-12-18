from rb.alerts import EMAIL_RX, release_changes
from rb.marts.features import build_peers, service_line
from rb.importer.history import _name_score


def test_service_line():
    assert service_line("470") == "Orthopedics and spine"
    assert service_line("871") == "Infectious disease and sepsis"
    assert service_line("291") == "Cardiology and cardiac surgery"
    assert service_line("x") == "Other"


def test_peers_same_kind_only():
    summary = [{"facility_id": str(i), "beds": 50 + i, "rural_urban": "Urban", "hospital_type": "Acute Care Hospitals",
                "critical_access": False} for i in range(15)]
    summary.append({"facility_id": "cah", "beds": 20, "rural_urban": "Rural", "hospital_type": "Critical Access Hospitals",
                    "critical_access": True})
    fin = {h["facility_id"]: {"medicare_day_share": 40.0, "medicaid_day_share": 10.0} for h in summary}
    peers = build_peers(summary, fin, {})
    assert len(peers["0"]) == 10 and all(p["facility_id"] != "cah" for p in peers["0"])
    assert peers["1"][0]["facility_id"] in ("0", "2")


def test_release_changes():
    api = {"1": {"releases": ["2026-01-01", "2026-04-01"],
                 "values": {"A": [[0, None, 3.0, None, None], [1, None, 4.0, None, None]], "B": [[0, "x", None, None, None]]}}}
    out = release_changes(api, {"A": {"plain_name": "Alpha"}})
    assert out == {"1": ["- Alpha: 3 -> 4"]}


def test_email_rx():
    assert EMAIL_RX.match("a.b@example.org") and not EMAIL_RX.match("bad@") and not EMAIL_RX.match("<x>@y.com")


def test_snapshot_file_match():
    assert _name_score("Rural Emergency Hospital Timely and Effective Care - Hospital", "REH_Timely_and_Effective_Care-Hospital.csv") == 1.0
    assert _name_score("Timely and Effective Care - Hospital", "REH_Timely_and_Effective_Care-Hospital.csv") < 1.0
