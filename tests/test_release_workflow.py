"""Offline integration and safety regressions, runnable with unittest or pytest."""
import contextlib
import csv
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio_rescue import cache_maintenance as cm
from audio_rescue.damage_audit import scan_frames,classify
from audio_rescue.demo import run_demo
from audio_rescue.filesystem import hash_file,read_cache
from audio_rescue.fingerprint import FingerprintResult,FingerprintError
from audio_rescue.fingerprint_cache import FingerprintCache
from audio_rescue.inventory import inventory,FIELDS
from audio_rescue.executor import execute_move_plan
from audio_rescue.models import MovePlan
from audio_rescue.planner import authorize_move_plan


class ReleaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve()
        self.root=self.base/"music";self.root.mkdir()
        for name in ["Artist","_VARIOS","_REVISAR","_DANADOS","_FRAGMENTOS"]:
            (self.root/name).mkdir()
        self.cache_path=self.base/"fingerprints.sqlite3"
        self.cache=FingerprintCache(self.cache_path)

    def add(self,folder,name,content):
        path=self.root/folder/name;path.write_bytes(content);return path

    def make_inventory(self):
        data,_=read_cache(self.cache_path)
        with contextlib.redirect_stdout(io.StringIO()):
            rows,dupes,summary=inventory(self.root,data,1)
        path=self.base/"inventory.csv"
        with path.open("w",encoding="utf-8-sig",newline="") as h:
            writer=csv.DictWriter(h,fieldnames=FIELDS);writer.writeheader()
            writer.writerows(rows)
        return path,dupes,summary

    def test_demo_end_to_end(self):
        self.assertTrue(run_demo(quiet=True))

    def test_inventory_exact_duplicates_not_deleted(self):
        a=self.add("Artist","a.mp3",b"same")
        b=self.add("_VARIOS","b.MP3",b"same")
        _,groups,summary=self.make_inventory()
        self.assertEqual(summary["physical_mp3"],2)
        self.assertEqual(len(groups),1)
        self.assertEqual(summary["exact_duplicate_extra_copies"],1)
        self.assertEqual(a.read_bytes(),b.read_bytes())

    def test_cache_selection_only_eligible_missing(self):
        a=self.add("Artist","a.mp3",b"a")
        b=self.add("_VARIOS","b.mp3",b"b")
        self.add("_DANADOS","damaged.mp3",b"bad")
        self.add("_REVISAR","held.mp3",b"held")
        self.cache.put(FingerprintResult(a,10.0,(1,2,3),True))
        path,_,_=self.make_inventory()
        before=hash_file(self.cache_path)[0]
        candidates,counts=cm.select_missing(self.root,path,read_cache(self.cache_path)[0])
        self.assertEqual([r[0] for r in candidates],[b])
        self.assertEqual(counts["VALID"],1)
        self.assertEqual(counts["EXCLUDED_WORKFLOW_FOLDER"],2)
        self.assertEqual(hash_file(self.cache_path)[0],before)

    def test_cache_backup_and_insert_only(self):
        a=self.add("Artist","a.mp3",b"a")
        path,_,_=self.make_inventory()
        candidates,_=cm.select_missing(self.root,path,read_cache(self.cache_path)[0])
        backup=self.base/"backup.sqlite3"
        cm.backup_cache(self.cache_path,backup)
        def calc(path,*args,**kwargs):
            return FingerprintResult(path,10.0,(5,6,7),True)
        row=cm.fill_one(candidates[0],self.cache,self.base/"fpcalc",calc)
        self.assertEqual(row["status"],"INSERTED")
        self.assertEqual(self.cache.get(a).fingerprint,(5,6,7))
        self.assertEqual(cm.fill_one(candidates[0],self.cache,self.base/"fpcalc",calc)["status"],"ALREADY_VALID")
        self.assertEqual(len(read_cache(backup)[0]),0)
        self.assertEqual(a.read_bytes(),b"a")

    def test_cache_changed_file_is_held(self):
        a=self.add("Artist","a.mp3",b"before")
        path,_,_=self.make_inventory()
        candidates,_=cm.select_missing(self.root,path,read_cache(self.cache_path)[0])
        a.write_bytes(b"after")
        def calc(*args,**kwargs):self.fail("Changed file must not be fingerprinted")
        row=cm.fill_one(candidates[0],self.cache,self.base/"fpcalc",calc)
        self.assertEqual(row["status"],"CHANGED")
        self.assertEqual(self.cache.count(),0)

    def test_cache_decoder_failure_is_recorded(self):
        a=self.add("Artist","a.mp3",b"bad")
        path,_,_=self.make_inventory()
        candidates,_=cm.select_missing(self.root,path,read_cache(self.cache_path)[0])
        def fail(*args,**kwargs):raise FingerprintError("controlled decode error")
        row=cm.fill_one(candidates[0],self.cache,self.base/"fpcalc",fail)
        self.assertEqual(row["status"],"FAILED")
        self.assertEqual(self.cache.count(),0)
        self.assertEqual(a.read_bytes(),b"bad")

    def test_destination_outside_collection_blocked(self):
        a=self.add("_REVISAR","a.mp3",b"safe")
        dest=self.base/"outside.mp3"
        plan=authorize_move_plan(MovePlan(a,dest,"test"),self.root/"_REVISAR")
        with self.assertRaises(RuntimeError):
            execute_move_plan(plan,self.root/"_REVISAR")
        self.assertTrue(a.is_file());self.assertFalse(dest.exists())

    def test_destination_case_collision_blocked(self):
        a=self.add("_REVISAR","a.mp3",b"source")
        dest=self.root/"Artist"/"A.mp3"
        plan=authorize_move_plan(MovePlan(a,dest,"test"),self.root/"_REVISAR")
        existing=self.add("Artist","a.mp3",b"other")
        with self.assertRaises((RuntimeError,FileExistsError)):
            execute_move_plan(plan,self.root/"_REVISAR")
        self.assertEqual(a.read_bytes(),b"source")
        self.assertEqual(existing.read_bytes(),b"other")

    def track_sqlite_connections(self):
        # Retain references so GC cannot hide a leaked OS file handle.
        real_connect=sqlite3.connect
        connections=[]
        class Tracked(sqlite3.Connection):
            closed=False
            def close(self):
                super().close()
                self.closed=True
        def connect(*args,**kwargs):
            kwargs["factory"]=Tracked
            con=real_connect(*args,**kwargs)
            connections.append(con)
            return con
        return connections,patch.object(sqlite3,"connect",side_effect=connect)

    def test_cache_connections_close_explicitly(self):
        a=self.add("Artist","a.mp3",b"a")
        b=self.add("Artist","b.mp3",b"b")
        connections,tracker=self.track_sqlite_connections()
        try:
            with tracker:
                cache=FingerprintCache(self.cache_path)
                cache.put(FingerprintResult(a,10.0,(1,2,3),True))
                self.assertIsNotNone(cache.get(a))
                self.assertEqual(cache.count(),1)
                path,_,_=self.make_inventory()
                candidates,_=cm.select_missing(self.root,path,read_cache(self.cache_path)[0])
                cm.backup_cache(self.cache_path,self.base/"backup.sqlite3")
                def calc(path,*args,**kwargs):
                    return FingerprintResult(path,10.0,(4,5,6),True)
                row=cm.fill_one(candidates[0],cache,self.base/"fpcalc",calc)
                self.assertEqual(row["status"],"INSERTED")
                self.assertIsNotNone(cache.get(b))
            self.assertGreater(len(connections),5)
            self.assertTrue(all(c.closed for c in connections),
                            "All SQLite handles must close without garbage collection")
        finally:
            for con in connections:
                if not con.closed:con.close()

    def test_move_journal_connections_close_explicitly(self):
        connections,tracker=self.track_sqlite_connections()
        try:
            with tracker:
                self.assertTrue(run_demo(quiet=True))
            self.assertGreater(len(connections),2)
            self.assertTrue(all(c.closed for c in connections),
                            "Move checks, apply and rollback must close the journal")
        finally:
            for con in connections:
                if not con.closed:con.close()

    def test_structural_chain_not_pcm_proof(self):
        # MPEG-1 Layer III, 128 kbps, 44.1 kHz, no padding; synthetic header only.
        frame=bytes.fromhex("FFFB9000")+bytes(413)
        evidence=scan_frames(b"prefix"+frame*4)
        self.assertEqual(evidence["mp3_longest_frames"],4)
        self.assertEqual(evidence["mp3_longest_offset"],6)
        self.assertEqual(classify(dict(evidence,decoded_seconds=0)),"NO_PCM_WITH_FRAME_CHAIN")


if __name__=="__main__":
    unittest.main()
