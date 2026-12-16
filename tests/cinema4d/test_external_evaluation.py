import tempfile
import unittest
from pathlib import Path
from capability_registry.external import rows
from host.cinema4d.external_session import ExternalSession

class Worker:
    namespace="a"*32;sequence=0;scene=None
    def __init__(self,directory):self.directory=directory
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,args)
        if method=="polygonize":(self.directory/"external-evaluated.c4d").write_bytes(b"fixture only")
        return "verified",{"get_fps":[24],"evaluate":[True],"polygonize":[True],"set_time":[]}[method]

class EvaluationTests(unittest.TestCase):
    def test_evaluated_scene_is_not_an_authored_checkpoint(self):
        with tempfile.TemporaryDirectory() as root:
            w=Worker(Path(root));s=ExternalSession(w)
            def call(method,args,receiver=None):
                ident=next(r["id"] for r in rows() if r["method"]==method)
                return s.invoke(ident,{"receiver_id":receiver or w.namespace+":document","arguments":args})["result"]
            self.assertEqual(call("get_fps",[])["value"],24)
            with self.assertRaises(ValueError):call("polygonize",[False])
            with self.assertRaises(ValueError):call("evaluate",[None,True,False,True,0])
            self.assertTrue(call("evaluate",[None,True,True,True,1])["value"])
            self.assertTrue(s.evaluated)
            with self.assertRaises(ValueError):call("save_copy",[])
            with self.assertRaises(ValueError):call("set_pos",[[0,0,0]],w.namespace+":e1")
            call("set_time",[1/24])
            self.assertTrue(call("evaluate",[None,True,True,True,1])["value"])
            result=call("polygonize",[False])
            self.assertTrue(result["value"]);self.assertTrue(s.closed)
            self.assertTrue(result["artifact"]["path"].endswith("external-evaluated.c4d"))
