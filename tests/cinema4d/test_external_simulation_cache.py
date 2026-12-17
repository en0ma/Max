import unittest
import tempfile
from pathlib import Path
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    def __init__(self,directory):self.directory=directory
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        if method=="save_copy":(self.directory/"external-cached.c4d").write_bytes(b"fixture cache")
        return "verified",{"first_tag":[ResourceArgument(0x20000001)],"get_type":[123],"cache_message":[True],"save_copy":[True]}[method]

class CacheTest(unittest.TestCase):
    def test_typed_tag_scope_and_cache_state_gate(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        directory=Path(temp.name)/("omni-"+Worker.namespace)
        directory.mkdir()
        (directory/"external-input.c4d").write_bytes(b"source")
        w=Worker(directory)
        w.identity=("a"*64,"2027000","b"*64)
        s=ExternalSession(w)
        def call(method,receiver,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        tag=call("first_tag",w.namespace+":e1",[])
        self.assertEqual(tag,w.namespace+":t536870913")
        self.assertEqual(call("get_type",tag,[]),123)
        with self.assertRaises(ValueError):call("cache_message",w.namespace+":e1",["MSG_DESCRIPTION_COMMAND","1000:1:0"])
        with self.assertRaises(ValueError):call("cache_message",tag,["MSG_UPDATE","1000:1:0"])
        with self.assertRaises(ValueError):call("remove_element",tag,[])
        self.assertTrue(call("cache_message",tag,["MSG_DESCRIPTION_COMMAND","1000:1:0"]))
        self.assertTrue(call("save_copy",w.namespace+":document",[]))
        self.assertTrue(s.closed)
        self.assertTrue(w.scene["path"].endswith("external-cached.c4d"))
        from host.cinema4d.external_checkpoint import load_manifest
        self.assertEqual(load_manifest(directory,w.namespace,"cached")["sha256"],w.scene["sha256"])
        self.assertFalse((w.directory/"checkpoint.json").exists())
