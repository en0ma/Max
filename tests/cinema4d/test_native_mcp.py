"""Transport fixtures exercise no Cinema 4D Python SDK or licensed host."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from host.cinema4d import native_mcp,rpc_lab as rpc
from host.cinema4d.native_wire import managed_request

class Process:
    def poll(self):return None

class NativeMcpTests(unittest.TestCase):
    def test_native_worker_transport_uses_existing_signatures_and_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            (directory/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027000").encode())
            self.assertEqual(worker.ready(),"2027000")
            # A native create reply is synthetic, not real SDK evidence.
            raw=rpc.scene_request(1,4,2,0,0,0,0)
            reply=rpc.RES.pack(rpc.MAGIC,1,0,1,2,0)
            (directory/"1.response").write_bytes(reply)
            self.assertEqual(worker.execute(raw),reply)
            self.assertEqual((directory/"1.request").read_bytes(),managed_request(raw,rpc.__dict__))
            with self.assertRaises(ValueError):worker.execute(rpc.scene_request(2,10,0,0,0,0,0))
            self.assertEqual(worker.sequence,1)
            with self.assertRaises(TimeoutError):worker.execute(rpc.scene_request(2,4,2,0,0,0,0))
            self.assertTrue(worker.failed)
            with self.assertRaises(RuntimeError):worker.execute(rpc.scene_request(3,4,2,0,0,0,0))
            self.assertFalse((directory/"3.request").exists())

    def test_native_catalog_excludes_python_dependent_artifacts(self):
        from capability_registry.scene_catalog import lab_catalog
        rows=lab_catalog()
        ids=native_mcp.enabled_opcodes(None)
        self.assertEqual(ids,{r["opcode"] for r in rows}-{10,36})
        self.assertNotIn(10,ids);self.assertNotIn(36,ids)
