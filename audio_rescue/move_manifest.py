"""Execute or reverse an approved Audio Rescue dry-run manifest.

Default mode checks the manifest without modifying music. --apply uses the
existing audio_rescue planner/executor; --rollback restores recorded moves.
The journal binds to the exact manifest hash, records intent before every
move, and verifies SHA-256 afterward. Held records never enter execution.
Version 2: --check-rollback inspects reversibility without changing anything.
Rollback uses a dedicated no-overwrite reverse operation, not the forward planner.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

READY = {"READY_EXISTING_ARTIST", "READY_NEW_ARTIST", "READY_VARIOS"}
ELIGIBLE_REVIEW = {"SUPPORTED_CANDIDATE", "SINGLE_EXCERPT_CANDIDATE"}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def key(path):
    return os.path.abspath(str(path)).replace("\\", "/").casefold()


def hash_file(path):
    before = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("File changed during hashing")
    return h.hexdigest(), after.st_size, after.st_mtime_ns


@dataclass(frozen=True)
class Entry:
    source: Path
    destination: Path
    plan_status: str
    review_action: str
    evidence: str
    sha256: str
    size: int
    mtime_ns: int
    reason: str


def load_manifest(plan, root):
    data = plan.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    manifest = json.loads(data)
    if manifest.get("schema") != 1 or manifest.get("mode") != "DRY_RUN":
        raise ValueError("Expected schema 1 DRY_RUN organization manifest")
    if key(Path(manifest["root"]).resolve()) != key(root):
        raise ValueError("Manifest root does not match the selected music root")
    review = root / "_REVISAR"
    if review.is_symlink() or getattr(review,"is_junction",lambda:False)() or key(review.resolve())!=key(review):
        raise ValueError("Review folder is redirected")
    pending = review.resolve()
    entries, sources, destinations = [], set(), set()
    for row in manifest["entries"]:
        if row.get("plan_status") not in READY:
            continue
        if (row.get("status") != "HIT" or row.get("review_action") not in ELIGIBLE_REVIEW
                or str(row.get("flags") or "").strip()):
            raise ValueError("A ready entry has unresolved evidence flags")
        src = Path(row["source"])
        dst = Path(row["destination"])
        if not src.is_absolute() or not dst.is_absolute():
            raise ValueError("Manifest paths must be absolute")
        if src.parent.resolve()!=pending or src.is_symlink() or src.suffix.casefold() != ".mp3":
            raise ValueError(f"Unsafe source: {src}")
        if (key(dst.parent.parent.resolve()) != key(root)
                or dst.suffix.casefold() != ".mp3"
                or dst.parent.name.casefold() != str(row["folder"]).casefold()
                or dst.parent.name.casefold() == "_revisar"
                or (dst.parent.name.startswith("_") and dst.parent.name.casefold() != "_varios")):
            raise ValueError(f"Unsafe destination: {dst}")
        if dst.parent.exists() and key(dst.parent.resolve().parent) != key(root):
            raise ValueError(f"Destination folder resolves outside the root: {dst.parent}")
        if row["plan_status"] == "READY_VARIOS" and dst.parent.name.casefold() != "_varios":
            raise ValueError("READY_VARIOS destination must be _VARIOS")
        if row["plan_status"] != "READY_VARIOS" and dst.parent.name.startswith("_"):
            raise ValueError("Artist proposal points to a workflow folder")
        checksum = str(row.get("sha256", "")).lower()
        if not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise ValueError(f"Missing or invalid SHA-256: {src}")
        size, mtime = int(row["size_bytes"]), int(row["mtime_ns"])
        if size < 0:
            raise ValueError("Negative file size")
        if key(src) in sources or key(dst) in destinations or key(src) == key(dst):
            raise ValueError("Duplicate source or destination in the ready plan")
        sources.add(key(src)); destinations.add(key(dst))
        entries.append(Entry(src,dst,row["plan_status"],row["review_action"],row.get("evidence",""),
                             checksum,size,mtime,str(row.get("reason") or "Approved organization plan")))
    return entries,digest,len(manifest["entries"])


def find_case_matches(path):
    if not path.parent.is_dir():
        return []
    return [p for p in path.parent.iterdir() if p.name.casefold() == path.name.casefold()]


def verify_as_expected(path, entry, *, check_mtime=False):
    try:
        if not path.is_file() or path.is_symlink():
            return False, "Path is not a regular non-symlink file"
        sha,size,mtime = hash_file(path)
        if sha != entry.sha256 or size != entry.size:
            return False, "SHA-256 or size differs from the manifest"
        if check_mtime and mtime != entry.mtime_ns:
            return False, "Modification timestamp differs from the manifest"
        return True,""
    except (OSError,RuntimeError) as exc:
        return False,f"{type(exc).__name__}: {exc}"


def physical_state(entry,root):
    try:
        if not entry.source.parent.resolve().is_relative_to((root/"_REVISAR").resolve()):
            return "UNSAFE_SOURCE","Source parent no longer resolves inside _REVISAR"
        if key(entry.destination.parent.parent.resolve()) != key(root):
            return "UNSAFE_DESTINATION","Destination no longer resolves inside music root"
        if entry.destination.parent.exists():
            if (not entry.destination.parent.is_dir() or entry.destination.parent.is_symlink()
                    or getattr(entry.destination.parent, "is_junction", lambda: False)()
                    or key(entry.destination.parent.resolve())!=key(entry.destination.parent)
                    or key(entry.destination.parent.resolve().parent)!=key(root)):
                return "UNSAFE_DESTINATION","Destination folder is not a direct safe folder"
        else:
            folders = find_case_matches(entry.destination.parent)
            if folders:
                return "FOLDER_COLLISION","A case-variant destination folder exists"
        source_matches=find_case_matches(entry.source)
        dest_matches=find_case_matches(entry.destination)
        if len(source_matches)>1 or len(dest_matches)>1:
            return "CASE_COLLISION","Multiple case variants"
        src=source_matches[0] if source_matches else None
        dst=dest_matches[0] if dest_matches else None
        if src and dst:
            return "BOTH_PRESENT","Preserve both files; manual review required"
        if not src and not dst:
            return "BOTH_MISSING","Neither original nor destination exists"
        if src:
            ok,reason=verify_as_expected(src,entry,check_mtime=True)
            return ("SOURCE_ONLY","") if ok else ("SOURCE_CHANGED",reason)
        ok,reason=verify_as_expected(dst,entry)
        return ("DESTINATION_ONLY","") if ok else ("DESTINATION_CHANGED",reason)
    except OSError as exc:
        return "CHECK_ERROR",f"{type(exc).__name__}: {exc}"


def engine(project):
    try:
        from audio_rescue.models import MovePlan
        from audio_rescue.planner import preflight_move_plan, authorize_move_plan
        from audio_rescue.executor import execute_move_plan
    except (ImportError,AttributeError) as exc:
        raise RuntimeError("Audio Rescue planner/executor imports unavailable") from exc
    return MovePlan,preflight_move_plan,authorize_move_plan,execute_move_plan


def preflight(entry,root,modules,*,reverse=False):
    MovePlan,check,_,_=modules
    src,dst=(entry.destination,entry.source) if reverse else (entry.source,entry.destination)
    review_root=root if reverse else (root/"_REVISAR").resolve()
    plan=MovePlan(source=src,destination=dst,reason=entry.reason)
    checks=tuple(check(plan,review_root))
    return plan,review_root,checks


def open_journal(path,plan_sha,root,entries,*,create):
    if not path.exists() and not create:
        return None
    if create:
        con=sqlite3.connect(path,timeout=15)
    else:
        con=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    con.row_factory=sqlite3.Row
    try:
        if create:
            con.execute("PRAGMA synchronous=FULL")
            con.executescript("""
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS operations (
                    source TEXT PRIMARY KEY,destination TEXT NOT NULL,sha256 TEXT NOT NULL,
                    plan_status TEXT NOT NULL,review_action TEXT NOT NULL,
                    state TEXT NOT NULL,detail TEXT,updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT NOT NULL,
                    state TEXT NOT NULL,detail TEXT,created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS created_folders (path TEXT PRIMARY KEY,created_at TEXT NOT NULL);
            """)
        meta=dict(con.execute("SELECT key,value FROM metadata"))
        if not meta:
            if not create:
                raise ValueError("Execution journal is missing its manifest binding")
            with con:
                con.executemany("INSERT INTO metadata VALUES (?,?)",
                                [("plan_sha256",plan_sha),("root",str(root)),("created_at",stamp())])
                con.executemany(
                    "INSERT INTO operations VALUES(?,?,?,?,?,'PENDING','',?)",
                    [(str(e.source),str(e.destination),e.sha256,e.plan_status,e.review_action,stamp())
                     for e in entries],
                )
        elif meta.get("plan_sha256")!=plan_sha or key(meta.get("root",""))!=key(root):
            raise ValueError("Execution journal belongs to a different plan or root")
        expected={str(e.source):(str(e.destination),e.sha256,e.plan_status,e.review_action) for e in entries}
        saved={row["source"]:(row["destination"],row["sha256"],row["plan_status"],row["review_action"])
               for row in con.execute("SELECT * FROM operations")}
        if saved!=expected:
            raise ValueError("Execution journal operations differ from the manifest")
        return con
    except Exception:
        con.close()
        raise


def get_state(con,entry):
    if con is None:
        return "PENDING"
    row=con.execute("SELECT state FROM operations WHERE source=?",(str(entry.source),)).fetchone()
    return row[0] if row else "PENDING"


def record(con,entry,state,detail=""):
    with con:
        con.execute("UPDATE operations SET state=?,detail=?,updated_at=? WHERE source=?",
                    (state,detail,stamp(),str(entry.source)))
        con.execute("INSERT INTO events(source,state,detail,created_at) VALUES(?,?,?,?)",
                    (str(entry.source),state,detail,stamp()))


def assess(entry,root,con):
    state=get_state(con,entry)
    observed,reason=physical_state(entry,root)
    if observed=="SOURCE_ONLY":
        if state=="MOVED":
            return "STATE_CONFLICT","Journal says moved, but source is present"
        if state=="ROLLBACK_INTENT":
            return "RECOVER_ROLLED_BACK","Interrupted rollback already completed"
        if not entry.destination.parent.is_dir() and entry.plan_status!="READY_NEW_ARTIST":
            return "DESTINATION_FOLDER_MISSING","Originally existing folder no longer exists"
        return "READY",""
    if observed=="DESTINATION_ONLY":
        if state=="MOVED":
            return "ALREADY_MOVED",""
        if state in {"MOVE_INTENT","ROLLBACK_INTENT"}:
            return "RECOVER_MOVED","Destination hash matches; recover interrupted state"
        return "UNTRACKED_DESTINATION","Destination exists without a recorded move"
    return observed,reason


def create_artist_folder(con,entry):
    folder=entry.destination.parent
    if folder.is_dir():
        return
    if entry.plan_status!="READY_NEW_ARTIST":
        raise RuntimeError("Cannot create a folder not approved in the dry-run")
    if find_case_matches(folder):
        raise RuntimeError("Destination folder collision")
    folder.mkdir()
    with con:
        con.execute("INSERT OR IGNORE INTO created_folders VALUES(?,?)",(str(folder),stamp()))


def execute_one(con,entry,root,modules):
    state,detail=assess(entry,root,con)
    if state=="ALREADY_MOVED":
        return state
    if state=="RECOVER_MOVED":
        record(con,entry,"MOVED",detail)
        return "RECOVERED_MOVED"
    if state=="RECOVER_ROLLED_BACK":
        record(con,entry,"ROLLED_BACK",detail)
        state="READY"
    if state!="READY":
        record(con,entry,"BLOCKED",f"{state}: {detail}")
        return f"BLOCKED_{state}"
    try:
        create_artist_folder(con,entry)
        observed,why=physical_state(entry,root)
        if observed!="SOURCE_ONLY":
            raise RuntimeError(f"Pre-move state changed: {observed}; {why}")
        plan,review_root,checks=preflight(entry,root,modules)
        if checks:
            raise RuntimeError("Original planner: "+ " | ".join(map(str,checks)))
        _,_,authorize,execute=modules
        authorized=authorize(plan,review_root)
    except Exception as exc:
        record(con,entry,"BLOCKED",f"{type(exc).__name__}: {exc}")
        return "BLOCKED_PREFLIGHT"
    record(con,entry,"MOVE_INTENT")
    failure=""
    try:
        execute(authorized,review_root)
    except Exception as exc:
        failure=f"{type(exc).__name__}: {exc}"
    observed,why=physical_state(entry,root)
    if observed=="DESTINATION_ONLY":
        record(con,entry,"MOVED",failure)
        return "MOVED"
    if observed=="SOURCE_ONLY":
        record(con,entry,"FAILED",failure or "Executor did not move the source")
        return "FAILED_SOURCE_PRESERVED"
    # Never delete either file or guess which copy to retain.
    record(con,entry,"MOVE_INTENT",f"UNSAFE: {observed}; {why}; {failure}")
    raise RuntimeError(f"Movement outcome uncertain for {entry.source.name}: {observed}; {why}. Stop and inspect journal.")


def rollback_assess(con,entry,root):
    """Read-only checks for reversing an operation already recorded in the journal."""
    state=get_state(con,entry)
    if state not in {"MOVED","MOVE_INTENT","ROLLBACK_INTENT"}:
        return "NOT_MOVED",f"Journal state: {state}"
    # Unlike the forward planner, a reversal must restore the original review path.
    # Reject redirected review directories and all redirected intermediate parents.
    pending=root/"_REVISAR"
    parent=entry.source.parent
    try:
        if not parent.is_relative_to(pending):
            return "ROLLBACK_BLOCKED","Original source is not lexically inside _REVISAR"
        for folder in (pending, *[pending.joinpath(*parent.relative_to(pending).parts[:i])
                                  for i in range(1,len(parent.relative_to(pending).parts)+1)]):
            if (not folder.is_dir() or folder.is_symlink()
                    or getattr(folder,"is_junction",lambda:False)()
                    or key(folder.resolve())!=key(folder)):
                return "ROLLBACK_BLOCKED",f"Unsafe or missing original folder: {folder}"
        observed,detail=physical_state(entry,root)
        if observed=="SOURCE_ONLY" and state in {"MOVE_INTENT","ROLLBACK_INTENT"}:
            return "RECOVER_ROLLED_BACK","Source hash matches; interrupted action already left it restored"
        if observed!="DESTINATION_ONLY":
            return "ROLLBACK_BLOCKED",f"{observed}; {detail}"
        # Exact path and original mtime are needed for a verified restoration.
        # No name normalization, collision suffix or rename guessing is permitted.
        if not entry.destination.is_file():
            return "ROLLBACK_BLOCKED","Recorded destination spelling no longer resolves"
        ok,why=verify_as_expected(entry.destination,entry,check_mtime=True)
        if not ok:
            return "ROLLBACK_BLOCKED",why
        if find_case_matches(entry.source):
            return "ROLLBACK_BLOCKED","Original filename already exists"
        # A same-volume operation avoids copy/delete and preserves file data.
        if entry.destination.stat().st_dev!=parent.stat().st_dev:
            return "ROLLBACK_BLOCKED","Cross-volume restoration is not supported"
        return "RESTORABLE","Destination matches manifest; original path is free"
    except (OSError,RuntimeError,ValueError) as exc:
        return "ROLLBACK_BLOCKED",f"{type(exc).__name__}: {exc}"


def restore_no_overwrite(entry):
    """Restore without replacement, including if another file appears at the target.

    Windows rename refuses an existing target. On POSIX, atomic hard-link
    creation refuses an existing target; preserve both names on any failure
    before the final unlink. Never fall back to a copy or an overwriting rename.
    """
    if find_case_matches(entry.source):
        raise FileExistsError(f"Original path is occupied: {entry.source}")
    if os.name=="nt":
        os.rename(entry.destination,entry.source)
    else:
        os.link(entry.destination,entry.source)
        if not os.path.samefile(entry.destination,entry.source):
            raise RuntimeError("Restored name does not reference the expected file")
        ok,why=verify_as_expected(entry.source,entry,check_mtime=True)
        if not ok:
            raise RuntimeError(f"Restored name failed verification: {why}")
        entry.destination.unlink()


def rollback_one(con,entry,root):
    state=get_state(con,entry)
    result,detail=rollback_assess(con,entry,root)
    if result=="NOT_MOVED":
        return result
    if result=="RECOVER_ROLLED_BACK":
        record(con,entry,"ROLLED_BACK",detail)
        return "RECOVERED_ROLLED_BACK"
    if result!="RESTORABLE":
        record(con,entry,state,f"ROLLBACK_BLOCKED: {detail}")
        return "ROLLBACK_BLOCKED"
    record(con,entry,"ROLLBACK_INTENT")
    failure=""
    try:
        # Recheck after durable intent. The native operation also refuses overwrite.
        result,detail=rollback_assess(con,entry,root)
        if result!="RESTORABLE":
            raise RuntimeError(f"State changed before restore: {result}; {detail}")
        restore_no_overwrite(entry)
    except Exception as exc:
        failure=f"{type(exc).__name__}: {exc}"
    observed,why=physical_state(entry,root)
    if observed=="SOURCE_ONLY":
        record(con,entry,"ROLLED_BACK",failure)
        return "ROLLED_BACK"
    if observed=="DESTINATION_ONLY":
        record(con,entry,"MOVED",failure or "Rollback did not move destination")
        return "ROLLBACK_FAILED_DESTINATION_PRESERVED"
    # For example, an interrupted POSIX hard-link restoration leaves both names.
    # Preserve both and stop rather than assuming either one may be deleted.
    record(con,entry,"ROLLBACK_INTENT",f"UNSAFE: {observed}; {why}; {failure}")
    raise RuntimeError(f"Rollback outcome uncertain for {entry.source.name}: {observed}; {why}. Stop and inspect journal.")


def export_journal(con,path):
    fields=["source","destination","sha256","plan_status","review_action","state","detail","updated_at"]
    temp=path.with_suffix(".csv.tmp")
    with temp.open("w",encoding="utf-8-sig",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader()
        for row in con.execute("SELECT * FROM operations ORDER BY rowid"):
            record_row=dict(row)
            for name,value in record_row.items():
                if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")):
                    record_row[name]="'"+value
            writer.writerow(record_row)
    os.replace(temp,path)


def queue_count(root):
    return sum(p.is_file() and p.suffix.casefold()==".mp3" for p in (root/"_REVISAR").rglob("*"))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--scope",choices=["supported","all"],default="supported")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--apply",action="store_true",help="Perform the recorded moves")
    mode.add_argument("--rollback",action="store_true",help="Restore previously recorded moves")
    mode.add_argument("--check-rollback",action="store_true",help="Verify rollback eligibility without changing files or journal")
    args=parser.parse_args(argv)
    root=args.root.resolve();plan=args.plan.resolve()
    if not (root/"_REVISAR").is_dir() or not plan.is_file():
        raise SystemExit("Music root, _REVISAR, or manifest not found.")
    if plan.is_relative_to(root):
        raise SystemExit("Manifest and execution journal must be outside the music collection.")
    try:
        entries,sha,review_total=load_manifest(plan,root)
        selected=[e for e in entries if args.scope=="all" or e.review_action=="SUPPORTED_CANDIDATE"]
        journal=plan.with_name(plan.stem+"_execution.sqlite3")
        report=plan.with_name(plan.stem+"_execution.csv")
        if (args.rollback or args.check_rollback) and not journal.is_file():
            raise ValueError("Execution journal not found; nothing is recorded to roll back")
        modules=engine(Path.cwd()) if args.apply else None
        if args.rollback:
            # Validate the existing binding before opening for writes.
            with closing(open_journal(journal,sha,root,entries,create=False)) as existing:
                pass
        con=open_journal(journal,sha,root,entries,create=args.apply or args.rollback)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        raise SystemExit(str(exc))
    print(f"Manifest: {plan} | ready entries: {len(entries)} / {review_total}",flush=True)
    print(f"Scope: {args.scope} | selected: {len(selected)} | mode: "
          f"{'ROLLBACK' if args.rollback else 'CHECK_ROLLBACK' if args.check_rollback else 'APPLY' if args.apply else 'CHECK'}",flush=True)
    before=queue_count(root)
    if args.check_rollback or args.rollback:
        print("Previous rollback block reasons:",
              dict(con.execute("SELECT detail,COUNT(*) FROM operations WHERE detail LIKE 'ROLLBACK_BLOCKED:%' GROUP BY detail")),flush=True)
    counts=Counter()
    fatal=""
    try:
        for entry in reversed(selected) if args.rollback else selected:
            if args.apply:
                result=execute_one(con,entry,root,modules)
            elif args.rollback:
                result=rollback_one(con,entry,root)
            elif args.check_rollback:
                result,detail=rollback_assess(con,entry,root)
                if result!="RESTORABLE":
                    print(f"  {entry.source.name} | {result} | {detail}",flush=True)
            else:
                result,detail=assess(entry,root,con)
                if result not in {"READY","ALREADY_MOVED"}:
                    print(f"  {entry.source.name} | {result} | {detail}",flush=True)
            counts[result]+=1
            if args.apply or args.rollback:
                print(f"  {entry.source.name} | {result}",flush=True)
        print("Run counts:",dict(counts),flush=True)
    except KeyboardInterrupt:
        fatal="Interrupted; the journal allows safe reconciliation and resume."
    except (OSError,RuntimeError,ValueError,sqlite3.Error) as exc:
        fatal=str(exc)
    finally:
        if con is not None:
            try:
                if args.apply or args.rollback:
                    export_journal(con,report)
                    print("Journal states:",dict(con.execute("SELECT state,COUNT(*) FROM operations GROUP BY state")),flush=True)
                    print(f"Execution journal: {journal}\nExecution report: {report}",flush=True)
            finally:
                con.close()
    print(f"_REVISAR MP3: {before} -> {queue_count(root)}",flush=True)
    if not (args.apply or args.rollback):
        print("Check only; no moves or journal writes executed.",flush=True)
    if args.check_rollback and not fatal:
        return int(any(k not in {"RESTORABLE","NOT_MOVED","RECOVER_ROLLED_BACK"} for k in counts))
    if fatal:
        print(f"STOPPED: {fatal}",flush=True)
        return 1
    if args.apply or args.rollback:
        return int(any(k.startswith(("BLOCKED","ROLLBACK_BLOCKED","FAILED","ROLLBACK_FAILED")) for k in counts))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
