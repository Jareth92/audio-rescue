"""Portable read-only helpers for inventory and cache maintenance."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path


def path_key(path):
    return os.path.abspath(str(path)).replace("\\", "/").casefold()


def redirected(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def iter_mp3(root):
    root=Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"Invalid music root: {root}")
    pending=[root]
    files=[]
    skipped=[]
    while pending:
        folder=pending.pop()
        for path in folder.iterdir():
            if redirected(path) or not path.resolve().is_relative_to(root):
                skipped.append(path)
            elif path.is_dir():
                pending.append(path)
            elif path.is_file() and path.suffix.casefold()==".mp3":
                files.append(path)
    files.sort(key=path_key)
    if len({path_key(p) for p in files})!=len(files):
        raise ValueError("Case-insensitive path collision in inventory")
    return files,skipped


def hash_file(path):
    before=path.stat()
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
        raise RuntimeError("File changed while reading SHA-256")
    return h.hexdigest(),after.st_size,after.st_mtime_ns


def read_cache(path):
    path=Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"Cache database not found: {path}")
    con=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        result=con.execute("PRAGMA quick_check").fetchone()[0]
        rows=con.execute("SELECT path,size,mtime_ns FROM fingerprints").fetchall()
    finally:
        con.close()
    cache={path_key(p):(size,mtime) for p,size,mtime in rows}
    if len(cache)!=len(rows):
        raise ValueError("Duplicate normalized cache keys")
    return cache,result


def safe_csv(value):
    return "'"+value if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")) else value
