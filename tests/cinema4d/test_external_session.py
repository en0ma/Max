import tempfile
import unittest
from pathlib import Path
from capability_registry.external import rows,generated_header
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32;sequence=0;scene=None
    def __init__(self,directory):self.directory=directory
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        result={"first_object":[ResourceArgument(1)],"get_name":["Original"],"set_name":[],"get_pos":[1.,2.,3.],
                "set_pos":[],"save_copy":[True]}
        if method=="save_copy":(self.directory/"external-result.c4d").write_bytes(b"fixture only")
        return "verified",result[method]

class ExternalTests(unittest.TestCase):
    def test_header(self):
        path=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_external.h"
        self.assertEqual(path.read_text(),generated_header())
    def test_external_scope(self):
        with tempfile.TemporaryDirectory() as root:
            worker=Worker(Path(root));s=ExternalSession(worker)
            def call(method,receiver,args):
                ident=next(r["id"] for r in rows() if r["method"]==method)
                return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]
            doc=worker.namespace+":document"
            node=call("first_object",doc,[])["value"]
            self.assertEqual(node,worker.namespace+":e1")
            self.assertEqual(call("get_name",node,[])["value"],"Original")
            self.assertEqual(call("get_pos",node,[])["value"],[1.,2.,3.])
            self.assertIsNone(call("set_name",node,["Edited",True])["value"])
            with self.assertRaises(ValueError):call("set_pos","b"*32+":e1",[[0,0,0]])
            with self.assertRaises(ValueError):call("set_name",node,["Edited",False])
            saved=call("save_copy",doc,[])
            self.assertTrue(saved["value"]);self.assertTrue(s.closed)
            self.assertTrue(Path(saved["artifact"]["path"]).is_file())
            with self.assertRaises(ValueError):call("get_name",node,[])
