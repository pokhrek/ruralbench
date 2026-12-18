import argparse
import sys

from rb.common.config import Settings
from rb.common.store import get_store
from rb.importer.run import MODES, RunRefused, Runner
from rb.importer.source import FileSource, Source


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m rb.importer")
    p.add_argument("--mode", choices=MODES, default="refresh")
    p.add_argument("--run-id")
    p.add_argument("--trigger-type", default="command line")
    p.add_argument("--triggered-by", default="")
    p.add_argument("--allow-row-change", action="store_true",
                   help="force mode override for the 20%% row-count rule")
    p.add_argument("--source-dir", help="read CSVs and metadata from a folder instead of CMS")
    p.add_argument("--publish", choices=["none", "local", "firebase"], default="local")
    p.add_argument("--out", default="./public", help="output folder for --publish local")
    a = p.parse_args(argv)
    s = Settings()
    store = get_store(s)
    source = FileSource(s, a.source_dir) if a.source_dir else Source(s)
    publisher = None
    if a.publish == "local":
        from rb.site.publish import LocalPublisher
        publisher = LocalPublisher(a.out)
    elif a.publish == "firebase":
        from rb.site.publish import FirebasePublisher
        publisher = FirebasePublisher(s)
    try:
        run = Runner(s, store, source, publisher=publisher).run(
            a.mode, run_id=a.run_id, trigger_type=a.trigger_type, triggered_by=a.triggered_by,
            allow_row_change=a.allow_row_change and a.mode == "force")
    except RunRefused as e:
        print(f"Refused: {e}")
        return 2
    return 0 if run["status"] in ("success", "no change", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
