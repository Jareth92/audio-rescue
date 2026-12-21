"""Read-only audit of the damaged/fragmented MP3 queue.

Checks MPEG Layer III frame chains and attempts local decoding to bounded
mono PCM held in memory. Results measure decodability, not musical identity
or completeness. No original files, tags, folders, or fingerprint database
are modified and no audio is sent to any network service.
"""
from __future__ import annotations

import argparse
import array
import csv
import hashlib
import math
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

GROUPS=("_DANADOS","_FRAGMENTOS")
SCAN_CAP=8*1024*1024
PCM_RATE=8000
PCM_CAP_SECONDS=180
TIMEOUT=20
V1_RATES=(0,32,40,48,56,64,80,96,112,128,160,192,224,256,320)
V2_RATES=(0,8,16,24,32,40,48,56,64,80,96,112,128,144,160)
SAMPLE_RATES=(44100,48000,32000)
FIELDS=("path","group","size_bytes","mtime_ns","sha256","signature",
        "scan_bytes","scan_capped","mp3_runs_ge_3","mp3_longest_frames",
        "mp3_longest_offset","mp3_contiguous_seconds","mp3_sample_rate",
        "decode_mode","ffmpeg_exit","decoded_seconds","pcm_capped",
        "pcm_peak","pcm_rms","signal_present","decode_errors",
        "decision","detail")


def is_redirected(path):
    return path.is_symlink() or getattr(path,"is_junction",lambda:False)()


def header_info(blob,offset):
    """Layer III header fields; only table-based bitrates (not free format)."""
    if offset+4>len(blob):
        return None
    h=int.from_bytes(blob[offset:offset+4],"big")
    if h & 0xFFE00000 != 0xFFE00000:
        return None
    version=(h>>19)&3
    layer=(h>>17)&3
    idx=(h>>12)&15
    rate_idx=(h>>10)&3
    padding=(h>>9)&1
    if version==1 or layer!=1 or idx in (0,15) or rate_idx==3 or (h&3)==2:
        return None
    rate=SAMPLE_RATES[rate_idx]//({3:1,2:2,0:4}[version])
    bitrate=(V1_RATES if version==3 else V2_RATES)[idx]
    length=(144000 if version==3 else 72000)*bitrate//rate+padding
    if length<4 or offset+length>len(blob):
        return None
    return version,rate,length,1152 if version==3 else 576


def scan_frames(blob):
    """Find chains of at least three consecutive complete compatible frames."""
    pos=0; best_count=0; best_offset=None; best_rate=None; best_seconds=0.0
    runs=0
    while pos<len(blob)-3:
        start=blob.find(b"\xff",pos)
        if start<0:
            break
        first=header_info(blob,start)
        if first is None:
            pos=start+1;continue
        version,rate,_,samples=first
        end=start;count=0
        while True:
            item=header_info(blob,end)
            if item is None or item[:2]!=(version,rate):
                break
            count+=1;end+=item[2]
        if count>=3:
            runs+=1
            seconds=count*samples/rate
            if seconds>best_seconds:
                best_count=count;best_offset=start;best_rate=rate;best_seconds=seconds
            pos=end
        else:
            pos=start+1
    return dict(mp3_runs_ge_3=runs,mp3_longest_frames=best_count,
                mp3_longest_offset=best_offset,mp3_contiguous_seconds=round(best_seconds,3),
                mp3_sample_rate=best_rate)


def signature(blob):
    if not blob:return "EMPTY"
    if blob.startswith(b"ID3"):return "ID3"
    if blob.startswith(b"RIFF") and blob[8:12]==b"WAVE":return "WAVE"
    if blob.startswith(b"fLaC"):return "FLAC"
    if blob.startswith(b"OggS"):return "OGG"
    if blob[:3] in (b"GIF",b"PNG") or blob.startswith(b"\x89PNG"):return "IMAGE"
    if blob.startswith(b"\xff\xd8\xff"):return "JPEG"
    if blob.startswith(b"PK\x03\x04"):return "ZIP"
    if blob[4:8]==b"ftyp":return "ISO_BMFF"
    if header_info(blob,0):return "MP3_HEADER"
    if not any(blob):return "ALL_ZERO_SCANNED"
    return "UNKNOWN"


def inspect_bytes(path):
    before=path.stat()
    h=hashlib.sha256()
    with path.open("rb") as handle:
        head=handle.read(SCAN_CAP)
        h.update(head)
        for data in iter(lambda:handle.read(1024*1024),b""):
            h.update(data)
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
        raise RuntimeError("Source changed during read")
    return head,h.hexdigest(),after


def find_ffmpeg(explicit):
    if explicit:
        p=Path(explicit)
        if not p.is_file():
            raise ValueError(f"FFmpeg not found: {p}")
        return str(p.resolve())
    try:
        import imageio_ffmpeg
        p=imageio_ffmpeg.get_ffmpeg_exe()
        if Path(p).is_file():return str(Path(p).resolve())
        found=shutil.which(p)
        if found:return found
    except (ImportError,RuntimeError,OSError):
        pass
    found=shutil.which("ffmpeg")
    if found:return found
    raise ValueError("FFmpeg missing; use --ffmpeg or install imageio-ffmpeg in the project environment")


def decode(path,ffmpeg,mode="AUTO",offset=None):
    args=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error",
          "-threads","1","-protocol_whitelist","file,pipe",
          "-format_whitelist","mp3,wav,flac,ogg,aac,mov,matroska,webm",
          "-probesize","1048576","-analyzeduration","5000000"]
    if mode=="FORCED_MP3":
        if offset:
            args+=["-skip_initial_bytes",str(offset)]
        args+=["-f","mp3"]
    args+=["-i",str(path),"-map","0:a:0","-vn","-sn","-dn",
           "-t",str(PCM_CAP_SECONDS),"-ac","1","-ar",str(PCM_RATE),
           "-c:a","pcm_s16le","-f","s16le","pipe:1"]
    try:
        proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                            timeout=TIMEOUT,check=False,
                            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        return dict(decode_mode=mode,ffmpeg_exit="TIMEOUT",
                    decoded_seconds=0.0,pcm_capped=False,pcm_peak=0,
                    pcm_rms=0.0,signal_present=False,decode_errors="Timed out")
    raw=proc.stdout
    samples=array.array("h")
    samples.frombytes(raw[:len(raw)//2*2])
    if sys.byteorder!="little":samples.byteswap()
    n=len(samples)
    peak=max((abs(v) for v in samples),default=0)
    rms=math.sqrt(sum(v*v for v in samples)/n) if n else 0.0
    secs=n/PCM_RATE
    errors=proc.stderr.decode("utf-8",errors="replace").strip()
    if len(errors)>600:errors=errors[:600]+" ..."
    return dict(decode_mode=mode,ffmpeg_exit=proc.returncode,decoded_seconds=round(secs,3),
                pcm_capped=secs>=PCM_CAP_SECONDS-0.01,pcm_peak=peak,pcm_rms=round(rms,2),
                signal_present=peak>50 and rms>=15,decode_errors=errors)


def classify(row):
    seconds=row.get("decoded_seconds",0)
    if seconds>0:
        if not row.get("signal_present"):
            return "PCM_NEAR_SILENCE"
        if seconds>=120:return "PCM_GE_120S"
        if seconds>=30:return "PCM_30_TO_120S"
        if seconds>=5:return "PCM_5_TO_30S"
        return "PCM_LT_5S"
    if row.get("ffmpeg_exit")=="TIMEOUT":return "DECODE_TIMEOUT"
    if row.get("mp3_longest_frames",0)>=3:return "NO_PCM_WITH_FRAME_CHAIN"
    return "NO_PCM_NO_FRAME_CHAIN"


def audit_one(task,ffmpeg):
    group,path=task
    row=dict(path=str(path),group=group)
    try:
        if is_redirected(path):
            raise ValueError("Redirected file; not opened")
        head,sha,st=inspect_bytes(path)
        row.update(size_bytes=st.st_size,mtime_ns=st.st_mtime_ns,sha256=sha,
                   signature=signature(head),scan_bytes=len(head),scan_capped=st.st_size>len(head))
        row.update(scan_frames(head))
        if st.st_size==0:
            row.update(decode_mode="SKIPPED_EMPTY",ffmpeg_exit="",decoded_seconds=0.0,
                       signal_present=False)
        else:
            auto=decode(path,ffmpeg)
            row.update(auto)
            if auto["decoded_seconds"]<1 and row["mp3_longest_frames"]>=3:
                forced=decode(path,ffmpeg,"FORCED_MP3",row["mp3_longest_offset"])
                if forced["decoded_seconds"]>auto["decoded_seconds"]:
                    row.update(forced)
                    row["detail"]="Forced MP3 decode of structurally supported bytes"
                elif forced["ffmpeg_exit"]=="TIMEOUT" and not auto["decoded_seconds"]:
                    row.update(forced)
        after=path.stat()
        if (st.st_size,st.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise RuntimeError("Source changed during decoding")
        row["decision"]=classify(row)
    except (OSError,ValueError,RuntimeError) as exc:
        row.update(decision="AUDIT_ERROR",detail=f"{type(exc).__name__}: {exc}")
    return row


def tasks_for(root):
    tasks=[]
    for group in GROUPS:
        folder=root/group
        if not folder.is_dir() or is_redirected(folder) or folder.resolve().parent!=root:
            raise ValueError(f"Missing or redirected group: {folder}")
        for path in sorted(folder.rglob("*"),key=lambda p:str(p).casefold()):
            if path.suffix.casefold()==".mp3" and path.is_file():
                if not path.resolve().is_relative_to(folder.resolve()):
                    raise ValueError(f"Path resolves outside group: {path}")
                tasks.append((group,path))
    return tasks


def safe_cell(v):
    if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
        return "'"+v
    return v


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--report-dir",type=Path,default=Path("reports"))
    parser.add_argument("--ffmpeg")
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args(argv)
    if not 1<=args.workers<=8:
        raise SystemExit("--workers must be between 1 and 8")
    root=args.root.resolve()
    reports=args.report_dir.resolve()
    if reports.is_relative_to(root):
        raise SystemExit("Report directory must be outside the music library")
    try:
        ffmpeg=find_ffmpeg(args.ffmpeg)
        tasks=tasks_for(root)
    except (ValueError,OSError) as exc:
        raise SystemExit(str(exc))
    print(f"FFmpeg: {ffmpeg}",flush=True)
    print("Targets:",dict(Counter(group for group,_ in tasks)),flush=True)
    print("Read-only decode: local PCM in memory, maximum 180s per file; no uploads or audio writes.",flush=True)
    reports.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output=reports/f"damage_audio_audit_{stamp}.csv"
    counts=defaultdict(Counter);seconds=defaultdict(float);frame_hits=Counter()
    leaders=[]
    with output.open("x",encoding="utf-8-sig",newline="") as h:
        writer=csv.DictWriter(h,fieldnames=FIELDS)
        writer.writeheader()
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for i,row in enumerate(pool.map(lambda task:audit_one(task,ffmpeg),tasks),1):
                writer.writerow({f:safe_cell(row.get(f,"")) for f in FIELDS})
                h.flush()
                group=row["group"]
                counts[group][row["decision"]]+=1
                if row.get("mp3_longest_frames",0)>=3:frame_hits[group]+=1
                if row["decision"].startswith("PCM_") and row.get("signal_present"):
                    dur=row["decoded_seconds"];seconds[group]+=dur
                    leaders.append((dur,Path(row["path"]).name,group,row["decode_mode"],row.get("ffmpeg_exit")))
                if i%25==0 or i==len(tasks):
                    print(f"[{i}/{len(tasks)}] {row['decision']} | {Path(row['path']).name}",flush=True)
    print("\n=== DAMAGE AUDIT SUMMARY ===",flush=True)
    for group in GROUPS:
        print(group,dict(counts[group]),flush=True)
        print(f"  frame-chain evidence: {frame_hits[group]} | decoded signal: {seconds[group]:.1f}s",flush=True)
    print("Longest decoded candidates (NOT proof of complete music):",flush=True)
    for dur,name,group,mode,exitcode in sorted(leaders,reverse=True)[:15]:
        print(f"  {group}/{name} | {dur:.3f}s | {mode} | exit={exitcode}",flush=True)
    print(f"Report: {output}",flush=True)
    print("No music files changed. No PCM does not prove that recovery is impossible.",flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
