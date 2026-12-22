import struct
import tempfile
import unittest
from pathlib import Path
from capability_registry.scene_catalog import contracts
from host.cinema4d.native_checkpoints import publish
from host.cinema4d.native_jobs import NativeJob,resolve

class NativeJobTests(unittest.TestCase):
    def test_stage_cursor_checkpoint_and_explicit_recovery(self):
        by_name={r["name"]:r["id"] for r in contracts()}
        plan=[[{"key":"cube","capability_id":by_name["create_object"],"arguments":{"kind":"cube","parent_id":""}}],
              [{"key":"move","capability_id":by_name["set_position"],"arguments":{"object_id":{"$result":"cube","path":["object_id"]},"position":[1,2,3]}}]]
        identity=("a"*64,"2027000","b"*64)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);workspace=root/"workspace";workspace.mkdir()
            job=NativeJob.create(root/"job",workspace,plan)
            def first(stage,results,prior):
                self.assertIsNone(prior)
                directory=workspace/("omni-"+"1"*32);directory.mkdir()
                (directory/"scene.c4d").write_bytes(b"first")
                (directory/"scene.state").write_bytes(b"OBS1"+struct.pack("<d",1))
                publish(directory,identity,"1"*32,2)
                return directory,identity,{"cube":{"object_id":"1"*32+":1"}}
            self.assertEqual(job.advance(0,first)["cursor"],1)
            def broken(*_):raise RuntimeError("native crash")
            with self.assertRaises(RuntimeError):job.advance(1,broken)
            restored=NativeJob(root/"job",workspace)
            self.assertTrue(restored.status()["uncertain"])
            with self.assertRaises(ValueError):restored.advance(1,broken)
            restored.recover(1)
            self.assertFalse(restored.status()["uncertain"])
            def second(stage,results,prior):
                self.assertEqual(prior.name,"omni-"+"1"*32)
                self.assertEqual(resolve(stage[0]["arguments"],results)["object_id"],"1"*32+":1")
                directory=workspace/("omni-"+"2"*32);directory.mkdir()
                (directory/"scene.c4d").write_bytes(b"second")
                (directory/"scene.state").write_bytes(b"OBS1"+struct.pack("<d",2))
                publish(directory,identity,"1"*32,4)
                return directory,identity,{"move":{"position":[1,2,3]}}
            self.assertTrue(restored.advance(1,second)["complete"])
            with self.assertRaises(ValueError):restored.advance(1,second)
            (workspace/("omni-"+"2"*32)/"scene.c4d").write_bytes(b"tampered")
            with self.assertRaises(ValueError):restored.status()
