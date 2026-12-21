"""Hash every MP3 and report exact duplicates without deleting anything."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path

from audio_rescue.filesystem import hash_file,iter_mp3,path_key,read_cache,safe_csv

FIELDS=("path","folder","size_bytes","mtime_ns","sha256","hash_status","cache_status","error")


def inventory(root,cache=None,workers=2):
    root=Path(root).resolve()
    files,skipped=iter_mp3(root)
    def inspect(path):
        parts=path.relative_to(root).parts
        row=dict(path=str(path),folder=parts[0] if len(parts)>1 else "(ROOT)",hash_status="ERROR",cache_status="UNKNOWN")
        try:
            sha,size,mtime=hash_file(path)
            row.update(sha256=sha,size_bytes=size,mtime_ns=mtime,hash_status="OK")
            if cache is not None:
                k=path_key(path)
                row["cache_status"]="MISSING" if k not in cache else "VALID" if cache[k]==(size,mtime) else "STALE"
        except (OSError,RuntimeError) as exc:
            row["error"]=str(exc)
        return row
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows=[]
        for i,row in enumerate(pool.map(inspect,files),1):
            rows.append(row)
            if i%100==0 or i==len(files):
                print(f"[{i}/{len(files)}] hashed",flush=True)
    groups=defaultdict(list)
    for row in rows:
        if row["hash_status"]=="OK":groups[row["sha256"]].append(row)
    duplicates=[g for g in groups.values() if len(g)>1]
    summary={"physical_mp3":len(rows),"hash_status":dict(Counter(r["hash_status"] for r in rows)),
             "folders":dict(Counter(r["folder"] for r in rows)),
             "bytes_hashed":sum(r.get("size_bytes",0) for r in rows),
             "exact_duplicate_groups":len(duplicates),
             "exact_duplicate_extra_copies":sum(len(g)-1 for g in duplicates),
             "cache_coverage":dict(Counter(r["cache_status"] for r in rows)),
             "skipped_redirected_paths":len(skipped)}
    return rows,duplicates,summary


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--report-dir",type=Path,required=True)
    parser.add_argument("--cache",type=Path)
    parser.add_argument("--workers",type=int,default=2,choices=range(1,9))
    a=parser.parse_args(argv)
    root=a.root.resolve();reports=a.report_dir.resolve()
    if reports.is_relative_to(root):raise SystemExit("Reports must be outside the music root")
    cache=None
    if a.cache:
        cache,integrity=read_cache(a.cache)
        if integrity!="ok":raise SystemExit("Cache integrity check failed")
    rows,duplicates,summary=inventory(root,cache,a.workers)
    reports.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    path=reports/f"inventory_{stamp}.csv"
    with path.open("x",encoding="utf-8-sig",newline="") as h:
        w=csv.DictWriter(h,fieldnames=FIELDS);w.writeheader()
        for row in rows:w.writerow({k:safe_csv(row.get(k,"")) for k in FIELDS})
    dup_path=reports/f"exact_duplicates_{stamp}.csv"
    with dup_path.open("x",encoding="utf-8-sig",newline="") as h:
        w=csv.writer(h);w.writerow(["group","sha256","copies","size_bytes","path"])
        for i,group in enumerate(duplicates,1):
            for r in group:w.writerow([i,r["sha256"],len(group),r["size_bytes"],safe_csv(r["path"])])
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    print(f"Inventory: {path}\nDuplicates: {dup_path}\nNo media or cache writes.")
    return int(summary["hash_status"].get("ERROR",0)>0 or bool(summary["skipped_redirected_paths"]))
