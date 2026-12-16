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
            with self.assertRaises(TimeoutError):worker.execute(rpc.scene_request(2,4,2,0,0,0,0))
            self.assertTrue(worker.failed)
            with self.assertRaises(RuntimeError):worker.execute(rpc.scene_request(3,4,2,0,0,0,0))
            self.assertFalse((directory/"3.request").exists())

    def test_native_catalog_retains_existing_managed_contracts(self):
        from capability_registry.scene_catalog import lab_catalog
        self.assertEqual(native_mcp.enabled_opcodes(None),{r["opcode"] for r in lab_catalog()})

    def test_native_save_requires_artifact_before_accepting_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"b"*32);directory.mkdir()
            raw=rpc.scene_request(1,10)
            reply=rpc.RES.pack(rpc.MAGIC,1,0,0,0,0)
            (directory/"1.response").write_bytes(reply)
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            with self.assertRaises(RuntimeError):worker.execute(raw)
            self.assertTrue(worker.failed)
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"b"*32);directory.mkdir()
            (directory/"1.response").write_bytes(reply)
            (directory/"scene.c4d").write_bytes(b"synthetic scene receipt fixture")
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            self.assertEqual(worker.execute(raw),reply)
            self.assertEqual(worker.scene["path"],str(directory/"scene.c4d"))
            self.assertEqual(len(worker.scene["sha256"]),64)
