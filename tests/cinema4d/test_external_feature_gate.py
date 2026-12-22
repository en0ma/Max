import tempfile
import unittest
from pathlib import Path
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_mcp import NativeProcess

class Process:
    def poll(self):return None

class ExternalFeatureGate(unittest.TestCase):
    def test_graph_advertisement_requires_native_feature_bit(self):
        with tempfile.TemporaryDirectory() as root:
            for value in (0,1):
                path=Path(root)/("omni-"+str(value)*32);path.mkdir()
                worker=NativeProcess(path,Process(),external=True)
                (path/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027100 0 G"+str(value)).encode())
                self.assertEqual(worker.ready(),"2027100")
                session=ExternalSession(worker)
                names={r["method"] for r in session.rows.values()}
                self.assertIn("first_object",names)
                self.assertEqual("get_graph" in names,bool(value))
                self.assertEqual("graph_connect" in names,bool(value))
            path=Path(root)/("omni-"+"a"*32);path.mkdir()
            worker=NativeProcess(path,Process(),external=True)
            (path/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027100 0").encode())
            with self.assertRaises(RuntimeError):worker.ready()
