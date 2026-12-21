"""Generate a read-only, hash-backed organization plan from the identity audit.

Only unflagged SUPPORTED_CANDIDATE and SINGLE_EXCERPT_CANDIDATE records
are proposed for movement. Existing artist folders take priority; new
artist folders are proposed only when at least two eligible files share
that artist. Singleton or unresolved collaboration destinations use
_VARIOS. No files or folders in the music library are modified.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ELIGIBLE_ACTIONS = {"SUPPORTED_CANDIDATE", "SINGLE_EXCERPT_CANDIDATE"}
READY = {"READY_EXISTING_ARTIST", "READY_NEW_ARTIST", "READY_VARIOS"}
FIELDS = [
    "source", "status", "review_action", "evidence", "flags", "artist", "title",
    "duration_seconds", "plan_status", "reason", "folder", "destination",
    "possible_aliases", "folder_exists", "sha256", "size_bytes", "mtime_ns",
    "legacy_preflight", "collision_sha256",
]
GENERIC_WORDS = {"grupo", "banda", "los", "las", "el", "la", "de", "del", "y",
                 "su", "sus", "and", "of", "the", "oficial", "topic", "vevo"}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)),
            *(f"LPT{i}" for i in range(1,10))}
COLLAB = re.compile(r"\s*(?:/|;|,\s+|\s+(?:feat\.?|ft\.?|featuring|&|x)\s+)\s*",
                    re.IGNORECASE)


def identity_key(text):
    folded = unicodedata.normalize("NFKD", text or "").casefold()
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in folded).split())


def path_key(path):
    # Use case-independent comparison even on the test platform.
    return os.path.abspath(str(path)).replace("\\", "/").casefold()


def safe_component(text, limit=120):
    original = unicodedata.normalize("NFC", str(text or "")).strip()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", original)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        raise ValueError("Empty Windows path component")
    if cleaned.split(".", 1)[0].upper() in RESERVED:
        cleaned = "_" + cleaned
    if len(cleaned) > limit:
        suffix = "-" + hashlib.sha256(original.encode("utf-8")).hexdigest()[:8]
        if limit <= len(suffix):
            raise ValueError("Path component budget too small")
        cleaned = cleaned[:limit-len(suffix)].rstrip(" .") + suffix
    return cleaned


def safe_filename(artist, title, folder):
    # Keep a conservative Windows path-length budget; avoid ambiguous truncation
    # by including a deterministic suffix whenever shortening is necessary.
    available = min(190, 239 - len(str(folder)) - 1 - len(".mp3"))
    if available < 24:
        raise ValueError("Destination path too long")
    return safe_component(f"{artist} - {title}", available) + ".mp3"


def digest_file(path):
    h = hashlib.sha256()
    before = path.stat()
    with path.open("rb") as handle:
        for data in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(data)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("File changed while hashing")
    return h.hexdigest(), after.st_size, after.st_mtime_ns


def csv_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def read_review(path):
    with path.open(encoding="utf-8-sig", newline="") as h:
        reader = csv.DictReader(h)
        required = {"query", "status", "review_action", "evidence", "flags", "artist", "title"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Expected the identity-audit review CSV")
        rows = list(reader)
    if not rows:
        raise ValueError("Review file is empty")
    seen = set()
    for row in rows:
        key = path_key(Path(row["query"]).resolve())
        if key in seen:
            raise ValueError(f"Duplicate physical source in review: {row['query']}")
        seen.add(key)
    return rows


def load_folders(root):
    existing = {}
    names_by_key = defaultdict(list)
    for child in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
        if (not child.is_dir() or child.is_symlink() or getattr(child,"is_junction",lambda:False)()
                or child.resolve().parent != root or child.resolve()!=child):
            continue
        existing[child.name.casefold()] = child
        if child.name.startswith("_"):
            continue
        names_by_key[identity_key(child.name)].append(child)
    return existing, names_by_key


def meaningful(key):
    return {word for word in key.split() if word not in GENERIC_WORDS and len(word) >= 3}


def possible_aliases(artist, names_by_key):
    needle = identity_key(artist)
    words = meaningful(needle)
    if not words:
        return []
    result = []
    for key, paths in names_by_key.items():
        if not key or key == needle:
            continue
        other = meaningful(key)
        if not other:
            continue
        subset = ((words <= other or other <= words)
                  and (len(words & other) >= 2 or any(len(w) >= 5 for w in words & other)))
        similarity = difflib.SequenceMatcher(None, needle, key, autojunk=False).ratio()
        if subset or (similarity >= .89 and len(needle) >= 6):
            result.extend(p.name for p in paths)
    return sorted(set(result), key=str.casefold)


def choose_folder(artist, root, existing, folders, artist_count, display_names):
    """Match existing names conservatively. Alias suggestions require review."""
    key = identity_key(artist)
    exact = folders.get(key, [])
    if len(exact) > 1:
        return None, "REVIEW_FOLDER_AMBIGUOUS", "Multiple existing normalized matches", [p.name for p in exact]
    if len(exact) == 1:
        return exact[0], "READY_EXISTING_ARTIST", "Exact normalized artist folder", []
    credits = [x.strip() for x in COLLAB.split(artist) if x.strip()]
    if len(credits) > 1:
        first = folders.get(identity_key(credits[0]), [])
        if len(first) > 1:
            return None, "REVIEW_FOLDER_AMBIGUOUS", "Multiple primary artist folders", [p.name for p in first]
        if len(first) == 1:
            return first[0], "READY_EXISTING_ARTIST", "First credited artist has an existing folder", []
        aliases = possible_aliases(credits[0], folders)
        if aliases:
            return None, "REVIEW_POSSIBLE_ALIAS", "Primary credit may alias an existing artist", aliases
        return existing.get("_varios"), "READY_VARIOS", "Collaboration without an exact primary artist folder", []
    aliases = possible_aliases(artist, folders)
    if aliases:
        return None, "REVIEW_POSSIBLE_ALIAS", "Possible existing artist alias; manual mapping needed", aliases
    if artist_count[key] < 2:
        return existing.get("_varios"), "READY_VARIOS", "Singleton artist; keep full artist/title in filename", []
    try:
        name = safe_component(display_names.get(key, artist), 100)
    except ValueError as exc:
        return None, "REVIEW_INVALID_NAME", str(exc), []
    if name.startswith("_"):
        return None, "REVIEW_INVALID_NAME", "New artist folder cannot use a reserved workflow prefix", []
    collision = existing.get(name.casefold())
    if collision:
        return None, "REVIEW_FOLDER_AMBIGUOUS", "Sanitized artist name collides with an existing folder", [collision.name]
    return root / name, "READY_NEW_ARTIST", "At least two unflagged candidates for this new artist", []


def get_legacy_preflight(project):
    try:
        from audio_rescue.models import MovePlan
        from audio_rescue.planner import preflight_move_plan
        return MovePlan, preflight_move_plan
    except (ImportError, AttributeError):
        return None


def check_existing_destination(destination, source_hash):
    if not destination.parent.exists():
        return "", ""
    try:
        matches = [p for p in destination.parent.iterdir()
                   if p.name.casefold() == destination.name.casefold()]
    except OSError as exc:
        return "REVIEW_DESTINATION_UNREADABLE", str(exc)
    if not matches:
        return "", ""
    if len(matches) != 1 or not matches[0].is_file():
        return "REVIEW_DESTINATION_COLLISION", "Existing directory or multiple case variants"
    try:
        existing_hash, _, _ = digest_file(matches[0])
    except (OSError, RuntimeError):
        return "REVIEW_DESTINATION_COLLISION", "Existing file could not be hashed"
    if existing_hash == source_hash:
        return "REVIEW_EXACT_DUPLICATE", existing_hash
    return "REVIEW_DESTINATION_COLLISION", existing_hash


def entry_from(row):
    return {
        "source": row["query"], "status": row["status"],
        "review_action": row["review_action"], "evidence": row.get("evidence", ""),
        "flags": row.get("flags", ""), "artist": row.get("artist", ""),
        "title": row.get("title", ""), "duration_seconds": row.get("duration_seconds", ""),
        "plan_status": "", "reason": "", "folder": "", "destination": "",
        "possible_aliases": [], "folder_exists": False, "sha256": "",
        "size_bytes": None, "mtime_ns": None, "legacy_preflight": "",
        "collision_sha256": "",
    }


def build_plan(rows, root, legacy=None):
    review_dir=root/"_REVISAR"
    if (review_dir.is_symlink() or getattr(review_dir,"is_junction",lambda:False)()
            or review_dir.resolve()!=review_dir):
        raise ValueError("Redirected review directory")
    pending = review_dir.resolve()
    existing, folders = load_folders(root)
    eligible = [r for r in rows if r["status"] == "HIT"
                and r["review_action"] in ELIGIBLE_ACTIONS
                and not r.get("flags", "").strip()
                and r.get("artist", "").strip() and r.get("title", "").strip()]
    counts = Counter(identity_key(r["artist"]) for r in eligible)
    spellings = defaultdict(Counter)
    for row in eligible:
        spellings[identity_key(row["artist"])][row["artist"].strip()] += 1
    display_names = {
        key: sorted(variants, key=lambda name: (-variants[name], name.casefold(), name))[0]
        for key, variants in spellings.items()
    }
    entries = []
    proposed_by_path = defaultdict(list)
    for row in rows:
        entry = entry_from(row)
        entries.append(entry)
        raw=Path(row["query"])
        src=raw.resolve()
        entry["source"] = str(raw.absolute())
        if (not raw.is_absolute() or raw.is_symlink() or src.parent!=pending
                or src.suffix.casefold()!=".mp3"):
            entry.update(plan_status="REVIEW_SOURCE_OUTSIDE_QUEUE", reason="Source must be an MP3 within _REVISAR")
            continue
        if not src.is_file():
            entry.update(plan_status="REVIEW_SOURCE_MISSING", reason="Source no longer exists")
            continue
        entry["source"] = str(src)
        if row["status"] != "HIT":
            entry.update(plan_status="KEEP_UNRESOLVED", reason="No confirmed usable track candidate")
            continue
        if row["review_action"] not in ELIGIBLE_ACTIONS or row.get("flags", "").strip():
            entry.update(plan_status="HELD_FOR_REVIEW", reason=row["review_action"] or "Evidence flags")
            continue
        artist, title = row["artist"].strip(), row["title"].strip()
        if not artist or not title:
            entry.update(plan_status="HELD_FOR_REVIEW", reason="Missing artist or title")
            continue
        folder, state, reason, aliases = choose_folder(artist,root,existing,folders,counts,display_names)
        entry.update(plan_status=state, reason=reason, possible_aliases=aliases)
        if state not in READY:
            continue
        if folder is None:
            entry.update(plan_status="REVIEW_DESTINATION_MISSING", reason="_VARIOS folder does not exist")
            continue
        try:
            if folder.parent.resolve() != root or (folder.exists() and folder.resolve().parent != root):
                raise ValueError("Destination folder must be a direct child of the music root")
            name = safe_filename(artist, title, folder)
            destination = folder / name
            digest, size, mtime = digest_file(src)
        except (OSError, ValueError, RuntimeError) as exc:
            entry.update(plan_status="REVIEW_PRECHECK", reason=str(exc))
            continue
        entry.update(folder=folder.name, destination=str(destination), folder_exists=folder.is_dir(),
                     sha256=digest, size_bytes=size, mtime_ns=mtime)
        collision, detail = check_existing_destination(destination,digest)
        if collision:
            entry["plan_status"] = collision
            if re.fullmatch(r"[0-9a-f]{64}",detail):
                entry["collision_sha256"] = detail
            else:
                entry["reason"] = detail
        elif folder.exists() and not folder.is_dir():
            entry.update(plan_status="REVIEW_DESTINATION_COLLISION", reason="Proposed folder is an existing file")
        elif folder.is_dir() and legacy:
            MovePlan, preflight = legacy
            try:
                checks = tuple(preflight(
                    MovePlan(source=src,destination=destination,reason=reason), pending
                ))
                entry["legacy_preflight"] = "OK" if not checks else " | ".join(str(v) for v in checks)
                if checks:
                    entry.update(plan_status="REVIEW_LEGACY_PREFLIGHT", reason=entry["legacy_preflight"])
            except Exception as exc:
                entry["legacy_preflight"] = f"Unavailable: {type(exc).__name__}"
        elif not folder.exists():
            entry["legacy_preflight"] = "Deferred until new folder exists"
        if entry["plan_status"] in READY:
            proposed_by_path[path_key(destination)].append(entry)
    for matches in proposed_by_path.values():
        if len(matches) > 1:
            for entry in matches:
                entry.update(plan_status="REVIEW_PLAN_COLLISION", reason="Multiple planned sources share one destination")
    # Detect two differently named new-artist identities collapsing after sanitization.
    new_folder_groups = defaultdict(set)
    for entry in entries:
        if entry["plan_status"] == "READY_NEW_ARTIST":
            new_folder_groups[entry["folder"].casefold()].add(identity_key(entry["artist"]))
    for entry in entries:
        if entry["plan_status"] == "READY_NEW_ARTIST" and len(new_folder_groups[entry["folder"].casefold()]) > 1:
            entry.update(plan_status="REVIEW_FOLDER_AMBIGUOUS", reason="Two new artist identities share the sanitized folder")
    # Any new physical file without a corresponding audit row remains held.
    represented = {path_key(e["source"]) for e in entries}
    for src in sorted(pending.rglob("*"), key=lambda p:str(p).casefold()):
        if src.is_file() and src.suffix.casefold()==".mp3":
            src=src.resolve()
            if src.is_relative_to(pending) and path_key(src) not in represented:
                entries.append(entry_from({"query":str(src),"status":"UNREPORTED","review_action":"UNREPORTED"}))
                entries[-1].update(plan_status="HELD_FOR_REVIEW",reason="New file absent from identity audit")
    return entries


def write_csv(path, entries):
    with path.open("x",encoding="utf-8-sig",newline="") as handle:
        w=csv.DictWriter(handle,fieldnames=FIELDS);w.writeheader()
        for entry in entries:
            row=dict(entry)
            row["possible_aliases"]=" | ".join(entry["possible_aliases"])
            w.writerow({field:csv_cell(row.get(field)) for field in FIELDS})


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--review",type=Path,required=True)
    parser.add_argument("--report-dir",type=Path,default=Path("reports"))
    args=parser.parse_args(argv)
    root=args.root.resolve()
    if not (root/"_REVISAR").is_dir():
        raise SystemExit("Music root or _REVISAR not found.")
    reports=args.report_dir.resolve()
    if reports.is_relative_to(root):
        raise SystemExit("Reports must be outside the music collection.")
    review=args.review
    if not review.is_file():
        raise SystemExit(f"Identity review not found: {review}")
    legacy=get_legacy_preflight(Path.cwd())
    print(f"Original planner preflight: {'available' if legacy else 'not available; internal prechecks used'}",flush=True)
    print(f"Review: {review}",flush=True)
    print("Building dry-run plan; no media, metadata or music folders will be modified.",flush=True)
    rows=read_review(review)
    entries=build_plan(rows,root,legacy)
    counts=dict(Counter(entry["plan_status"] for entry in entries))
    ready=[entry for entry in entries if entry["plan_status"] in READY]
    new_folders=sorted({entry["folder"] for entry in ready if entry["plan_status"]=="READY_NEW_ARTIST"},key=str.casefold)
    timestamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    reports.mkdir(parents=True,exist_ok=True)
    basename=f"organization_plan_{timestamp}"
    csv_path=reports/f"{basename}.csv"
    json_path=reports/f"{basename}.json"
    write_csv(csv_path,entries)
    manifest={
        "schema":1,"created_utc":timestamp,"mode":"DRY_RUN",
        "root":str(root),"review_path":str(review.resolve()),
        "review_sha256":digest_file(review)[0],"status_counts":counts,
        "new_artist_folders":new_folders,"entries":entries,
    }
    with json_path.open("x",encoding="utf-8") as handle:
        json.dump(manifest,handle,ensure_ascii=False,indent=2)
        handle.write("\n")
    print("Plan status counts:",counts,flush=True)
    print(f"Review rows: {len(entries)} | ready proposals: {len(ready)} | held: {len(entries)-len(ready)}",flush=True)
    print("New artist folders proposed:",new_folders,flush=True)
    print("Evidence among ready proposals:",dict(Counter(e["evidence"] for e in ready)),flush=True)
    print("First proposed destinations:",flush=True)
    for entry in ready[:12]:
        print(f"  {Path(entry['source']).name} -> {entry['folder']} / {Path(entry['destination']).name}",flush=True)
    print("Alias review examples:",flush=True)
    for entry in [e for e in entries if e["plan_status"]=="REVIEW_POSSIBLE_ALIAS"][:12]:
        print(f"  {entry['artist']} -> {', '.join(entry['possible_aliases'])}",flush=True)
    print(f"CSV plan: {csv_path}\nJSON plan: {json_path}",flush=True)
    print("No moves executed.",flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
