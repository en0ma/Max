import tempfile
import unittest
from pathlib import Path
from capability_registry.external import rows
from host.cinema4d.native_jobs import NativeJob,resolve
from host.cinema4d.external_checkpoint import publish

class ExternalJobTests(unittest.TestCase):
    def test_manifest_isolation(self):
        from host.cinema4d.external_checkpoint import OUTPUTS,publish_manifest,load_manifest
        ns="c"*32
        for kind,name in OUTPUTS.items():
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                directory=Path(tmp)/("omni-"+ns)
                directory.mkdir()
                source=directory/"external-input.c4d"
                source.write_bytes(b"source")
                path=directory/name
                path.hardlink_to(source)
                with self.assertRaises(ValueError):publish_manifest(directory,ns,kind)
                path.unlink()
                path.write_bytes(b"output")
                data=publish_manifest(directory,ns,kind)
                self.assertEqual(load_manifest(directory,ns,kind),data)
                with self.assertRaises(ValueError):load_manifest(directory,"d"*32,kind)
                source.write_bytes(b"modified")
                with self.assertRaises(ValueError):load_manifest(directory,ns,kind)
                source.write_bytes(b"source")
                (directory/"artifact.json").write_text("{}")
                with self.assertRaises(ValueError):load_manifest(directory,ns,kind)

    def test_authored_copy_chain_and_scope(self):
        ids={r["method"]:r["id"] for r in rows()}
        plan=[[{"key":"root","capability_id":ids["first_object"],"arguments":{"receiver_id":{"$document":True},"arguments":[]}}],
              [{"key":"root2","capability_id":ids["first_object"],"arguments":{"receiver_id":{"$document":True},"arguments":[]}}]]
        identity=("a"*64,"2027000","b"*64)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);workspace=root/"work";workspace.mkdir()
            original=root/"input.c4d";original.write_bytes(b"source")
            job=NativeJob.create(root/"job",workspace,plan,source=original)
            def stage(calls,results,prior):
                number=1 if prior is None else 2
                nonce=str(number)*32;directory=workspace/("omni-"+nonce);directory.mkdir()
                src=job.root/"source.c4d" if prior is None else prior/"external-result.c4d"
                (directory/"external-input.c4d").write_bytes(src.read_bytes())
                (directory/"external-result.c4d").write_bytes(b"stage"+bytes([number]))
                publish(directory,identity,nonce,2)
                self.assertEqual(resolve(calls[0]["arguments"],results,nonce+":document")["receiver_id"],nonce+":document")
                return directory,identity,{calls[0]["key"]:{"value":nonce+":e1"}}
            self.assertEqual(job.advance(0,stage)["cursor"],1)
            def partial(calls,results,prior):
                incomplete=workspace/("omni-"+"3"*32)
                incomplete.mkdir()
                (incomplete/"external-result.c4d").write_bytes(b"partial")
                raise RuntimeError("worker interrupted")
            with self.assertRaises(RuntimeError):job.advance(1,partial)
            resumed=NativeJob(job.root,workspace)
            self.assertTrue(resumed.status()["uncertain"])
            pending=resumed.pending_path(1)
            expected=pending.read_bytes()
            pending.write_bytes(expected[:-1])
            with self.assertRaises(ValueError):resumed.recover(1)
            pending.write_bytes(expected)
            with self.assertRaises(ValueError):resumed.recover(True)
            resumed.recover(1)
            self.assertEqual(resumed.status()["checkpoint"],"omni-"+"1"*32)
            self.assertTrue(NativeJob(job.root,workspace).advance(1,stage)["complete"])
            self.assertEqual(original.read_bytes(),b"source")
            (workspace/("omni-"+"1"*32)/"external-result.c4d").write_bytes(b"tampered")
            with self.assertRaises(ValueError):job.status()
    def test_evaluation_not_a_resumable_authored_stage(self):
        from host.cinema4d.native_jobs import validate
        for method in ("evaluate","cache_points","deform_cache_points"):
            ident=next(r["id"] for r in rows() if r["method"]==method)
            with self.assertRaises(ValueError):validate([[{"key":"eval","capability_id":ident,"arguments":{}}]],external=True)

    def test_same_bytes_cannot_reuse_a_prior_document(self):
        ident=next(r["id"] for r in rows() if r["method"]=="first_object")
        plan=[[{"key":k,"capability_id":ident,"arguments":{"receiver_id":{"$document":True},"arguments":[]}}]
              for k in ("one","two","three")]
        identity=("a"*64,"2027000","b"*64)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            workspace=root/"work"
            workspace.mkdir()
            source=root/"source.c4d"
            source.write_bytes(b"unchanged")
            job=NativeJob.create(root/"job",workspace,plan,source=source)
            def stage(calls,results,prior):
                key=calls[0]["key"]
                nonce=("2" if key=="two" else "1")*32
                directory=workspace/("omni-"+nonce)
                if not directory.exists():
                    directory.mkdir()
                    for suffix in ("input","result"):
                        (directory/("external-"+suffix+".c4d")).write_bytes(source.read_bytes())
                    publish(directory,identity,nonce,2)
                return directory,identity,{key:{"value":nonce+":e1"}}
            job.advance(0,stage)
            job.advance(1,stage)
            with self.assertRaisesRegex(ValueError,"reused"):job.advance(2,stage)
            self.assertTrue(job.status()["uncertain"])
            job.recover(2)
            self.assertEqual(job.status()["cursor"],2)
            (job.root/"source.c4d").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"source changed"):job.status()
