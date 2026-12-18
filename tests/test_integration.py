"""QA-2: running the import twice on a fixed sample; the second run reports no change.
Also checks change counting when one value changes and one hospital disappears."""
import csv
import io
import shutil
from pathlib import Path

from rb.common.config import Settings
from rb.common.store import LocalStore
from rb.importer.run import Runner
from rb.importer.source import FileSource
from rb.site.publish import LocalPublisher

SAMPLE = Path(__file__).parent / "sample"


def make(tmp_path):
    src = tmp_path / "src"
    shutil.copytree(SAMPLE, src)
    s = Settings()
    s.local_dir = tmp_path / "data"
    store = LocalStore(s)
    runner = Runner(s, store, FileSource(s, src), publisher=LocalPublisher(tmp_path / "public"), log=lambda *a: None)
    return s, store, runner, src


def test_twice_no_change(tmp_path):
    s, store, runner, _ = make(tmp_path)
    r1 = runner.run("refresh")
    assert r1["status"] == "success", r1["message"]
    assert r1["rows_inserted"] > 0
    n_h = len(store.read("core.hospital"))
    assert n_h == len(list((tmp_path / "public" / "hospital").iterdir()))
    r2 = runner.run("refresh")
    assert r2["status"] == "no change"
    r3 = runner.run("force")  # force reloads; nothing actually differs
    assert r3["status"] == "success"
    assert r3["rows_inserted"] == r3["rows_updated"] == r3["rows_deleted"] == 0


def test_change_counts(tmp_path):
    s, store, runner, src = make(tmp_path)
    runner.run("refresh")
    f = src / "rrqw-56er.csv"
    rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
    tx = [r for r in rows if r["State"] == "TX"]
    tx[0]["Score"] = "9.99"
    rows = [r for r in rows if r is not tx[1]]
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0].keys()), quoting=csv.QUOTE_MINIMAL)
    w.writeheader()
    w.writerows(rows)
    f.write_text(out.getvalue())
    r = runner.run("force")
    assert r["status"] == "success", r["message"]
    assert r["rows_updated"] == 1 and r["rows_deleted"] == 1 and r["rows_inserted"] == 0


def test_failed_required_leaves_data(tmp_path):
    s, store, runner, src = make(tmp_path)
    runner.run("refresh")
    before = store.read("core.hospital")
    (src / "xubh-q36u.csv").write_text('"Facility ID","State"\n')  # no Texas rows
    r = runner.run("force")
    assert r["status"] == "failed"
    assert "not changed" in r["message"]
    assert store.read("core.hospital") == before
