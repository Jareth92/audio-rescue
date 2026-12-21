"""Plan or backfill missing fingerprints for artist folders and _VARIOS.

Default is a dry run. Only --apply writes missing entries, after a SQLite
backup. The inventory must contain SHA-256 and file signatures, and a file
must match that inventory immediately before and after fingerprinting.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path

from audio_rescue.filesystem import hash_file,iter_mp3,path_key,read_cache,safe_csv
from audio_rescue.fingerprint import FingerprintError,calculate_fingerprint
from audio_rescue.fingerprint_cache import FingerprintCache

FIELDS=("path","folder","status","detail","fingerprint_frames","duration_seconds")


def select_missing(root,inventory,cache):
    root=Path(root).resolve()
    files,skipped=iter_mp3(root)
    if skipped:raise ValueError("Redirected paths detected; use a clean collection root")
    paths={path_key(p):p for p in files}
    seen=set();candidates=[];counts=Counter()
    with Path(inventory).open(encoding="utf-8-sig",newline="") as h:
        reader=csv.DictReader(h)
        if not {"path","sha256","size_bytes","mtime_ns","hash_status"}.issubset(reader.fieldnames or []):
            raise ValueError("Inventory missing required SHA-256/signature fields")
        for row in reader:
            k=path_key(row["path"])
            if k in seen:raise ValueError("Duplicate path in inventory")
            seen.add(k)
            p=paths.get(k)
            if p is None:
                counts["MISSING_FROM_DISK"]+=1;continue
            parts=p.relative_to(root).parts
            if len(parts)<2 or (parts[0].startswith("_") and parts[0].casefold()!="_varios"):
                counts["EXCLUDED_WORKFLOW_FOLDER"]+=1;continue
            try:
                st=p.stat()
                expected=(int(row["size_bytes"]),int(row["mtime_ns"]))
                if row["hash_status"]!="OK" or not re.fullmatch("[0-9a-f]{64}",row["sha256"]):
                    counts["UNVERIFIED_INVENTORY"]+=1;continue
                if (st.st_size,st.st_mtime_ns)!=expected:
                    counts["CHANGED_SINCE_INVENTORY"]+=1;continue
                if k in cache:
                    counts["VALID" if cache[k]==expected else "STALE_HELD"]+=1;continue
                candidates.append((p,parts[0],row["sha256"],*expected))
            except (ValueError,OSError,TypeError):
                counts["UNVERIFIED_INVENTORY"]+=1
    counts["NOT_IN_INVENTORY"]=len(set(paths)-seen)
    counts["READY_MISSING"]=len(candidates)
    return candidates,counts


def backup_cache(path,backup):
    if backup.exists():raise FileExistsError(backup)
    # Reserve the backup name exclusively; SQLite writes only this new file.
    with backup.open("xb"):pass
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as source, \
            closing(sqlite3.connect(backup)) as target:
        with target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise RuntimeError("Backup integrity check failed")


def fill_one(candidate,cache,fpcalc,calculator=calculate_fingerprint):
    path,folder,sha,size,mtime=candidate
    row=dict(path=str(path),folder=folder)
    expected=(sha,size,mtime)
    try:
        if hash_file(path)!=expected:
            return dict(row,status="CHANGED",detail="File differs from inventory")
        # Recheck the current cache, not only the starting snapshot.
        if cache.get(path) is not None:
            return dict(row,status="ALREADY_VALID",detail="")
        result=calculator(path,fpcalc,raw=True,timeout_seconds=60.0)
        if (not result.raw or not isinstance(result.fingerprint,tuple) or not result.fingerprint
                or not math.isfinite(result.duration_seconds) or result.duration_seconds<=0
                or path_key(result.path)!=path_key(path)):
            raise ValueError("Invalid or mismatched fingerprint evidence")
        if hash_file(path)!=expected:
            return dict(row,status="CHANGED",detail="Source changed during fingerprinting")
        # Insert only; never update an existing row, even if another process
        # populated the path after planning. Use the original cache schema.
        with closing(sqlite3.connect(cache.database_path,timeout=15)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            if any(path_key(r[0])==path_key(path) for r in con.execute("SELECT path FROM fingerprints")):
                return dict(row,status="ALREADY_PRESENT",detail="Existing row preserved")
            st=path.stat()
            if (st.st_size,st.st_mtime_ns)!=(size,mtime):
                return dict(row,status="CHANGED",detail="File signature changed before insertion")
            con.execute("INSERT INTO fingerprints(path,size,mtime_ns,duration_seconds,fingerprint_json) VALUES(?,?,?,?,?)",
                        (str(path.resolve()),size,mtime,result.duration_seconds,
                         json.dumps(list(result.fingerprint),separators=(",",":"))))
        return dict(row,status="INSERTED",detail="",fingerprint_frames=len(result.fingerprint),
                    duration_seconds=result.duration_seconds)
    except (OSError,ValueError,RuntimeError,sqlite3.Error,FingerprintError) as exc:
        return dict(row,status="FAILED",detail=f"{type(exc).__name__}: {exc}")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--inventory",type=Path,required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--report-dir",type=Path,required=True)
    parser.add_argument("--fpcalc",type=Path,required=True)
    parser.add_argument("--apply",action="store_true")
    a=parser.parse_args(argv)
    root=a.root.resolve();report_dir=a.report_dir.resolve();cache_path=a.cache.resolve()
    if any(p.is_relative_to(root) for p in (report_dir,cache_path,a.inventory.resolve())):
        raise SystemExit("Inventory, cache and reports must be outside the audio root")
    if a.apply and not a.fpcalc.is_file():raise SystemExit("fpcalc executable not found")
    cache_rows,integrity=read_cache(cache_path)
    if integrity!="ok":raise SystemExit("Cache integrity check failed")
    candidates,counts=select_missing(root,a.inventory,cache_rows)
    print("Selection:",dict(counts),flush=True)
    print(f"Cache rows before: {len(cache_rows)} | mode: {'APPLY_BACKFILL' if a.apply else 'CHECK_ONLY'}",flush=True)
    report_dir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    report=report_dir/f"cache_backfill_{stamp}.csv"
    cache=None
    if a.apply and candidates:
        backup=report_dir/f"fingerprints_backup_{stamp}.sqlite3"
        backup_cache(cache_path,backup)
        print(f"Backup: {backup}",flush=True)
        cache=FingerprintCache(cache_path)
    outcomes=Counter()
    with report.open("x",encoding="utf-8-sig",newline="") as h:
        writer=csv.DictWriter(h,fieldnames=FIELDS);writer.writeheader()
        for i,candidate in enumerate(candidates,1):
            if cache is not None:
                row=fill_one(candidate,cache,a.fpcalc)
            else:
                p,folder,_,_,_=candidate
                row=dict(path=str(p),folder=folder,status="WOULD_COMPUTE",detail="Full SHA-256 rechecked on apply")
            outcomes[row["status"]]+=1
            writer.writerow({k:safe_csv(row.get(k,"")) for k in FIELDS});h.flush()
            if cache is not None and (i%10==0 or i==len(candidates)):
                print(f"[{i}/{len(candidates)}] {row['status']} | {candidate[0].name}",flush=True)
    after,integrity=read_cache(cache_path)
    print("Outcomes:",dict(outcomes),flush=True)
    print(f"Cache rows: {len(cache_rows)} -> {len(after)} | integrity: {integrity}",flush=True)
    print(f"Report: {report}\nNo music files modified.",flush=True)
    return int(integrity!="ok" or bool(outcomes["FAILED"] or outcomes["CHANGED"]))
