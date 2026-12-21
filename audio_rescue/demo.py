"""Offline demonstration using temporary synthetic files, not real music."""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory

from audio_rescue.filesystem import hash_file
from audio_rescue import organization,move_manifest,inventory


def run_demo(quiet=False):
    with TemporaryDirectory(prefix="audio-rescue-demo-") as folder:
        base=Path(folder).resolve();root=base/"music";reports=base/"reports"
        review=root/"_REVISAR";artist=root/"Demo Artist"
        review.mkdir(parents=True);artist.mkdir();(root/"_VARIOS").mkdir()
        reports.mkdir()
        source=review/"synthetic_001.mp3"
        source.write_bytes(b"Audio Rescue synthetic payload: NOT a real MP3\n")
        sha=hash_file(source)[0]
        held=review/"synthetic_unknown.mp3";held.write_bytes(b"unresolved synthetic file")
        csv_path=reports/"review.csv"
        with csv_path.open("w",encoding="utf-8-sig",newline="") as h:
            w=csv.DictWriter(h,fieldnames=["query","status","review_action","evidence","flags","artist","title","duration_seconds"])
            w.writeheader()
            w.writerow(dict(query=str(source),status="HIT",review_action="SUPPORTED_CANDIDATE",
                             evidence="TWO_EXCERPTS_AGREE",flags="",artist="Demo Artist",title="Demo Track",
                             duration_seconds="0"))
            w.writerow(dict(query=str(held),status="NO_MATCH",review_action="KEEP_UNRESOLVED",
                             evidence="UNRESOLVED"))
        def stage(function,args):
            output = io.StringIO()
            if quiet:
                with contextlib.redirect_stdout(output):
                    code = function(args)
            else:
                code = function(args)
            if code:
                raise RuntimeError(
                    f"Demo stage failed: {function.__module__}\n"
                    f"Arguments: {args}\n"
                    f"Exit code: {code}\n"
                    f"Output:\n{output.getvalue()}"
                )
        stage(organization.main,["--root",str(root),"--review",str(csv_path),"--report-dir",str(reports)])
        manifest=next(reports.glob("organization_plan_*.json"))
        common=["--root",str(root),"--plan",str(manifest),"--scope","all"]
        stage(move_manifest.main,common+["--apply"])
        destination=artist/"Demo Artist - Demo Track.mp3"
        if source.exists() or hash_file(destination)[0]!=sha or not held.exists():
            raise RuntimeError("Demo move verification failed")
        stage(move_manifest.main,common+["--check-rollback"])
        stage(move_manifest.main,common+["--rollback"])
        if destination.exists() or hash_file(source)[0]!=sha or not held.exists():
            raise RuntimeError("Demo rollback verification failed")
        stage(inventory.main,["--root",str(root),"--report-dir",str(reports)])
    return True


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    print("Synthetic filesystem demonstration; no external recognition or real music.")
    run_demo()
    print("PASS: plan, apply, verify SHA-256, reverse, inventory and preserve unresolved record.")
    return 0
