import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        return "verified",{"first_tag":[ResourceArgument(0x20000001)],"get_type":[123],"cache_message":[True]}[method]

class CacheTest(unittest.TestCase):
    def test_typed_tag_scope_and_cache_state_gate(self):
        w=Worker();s=ExternalSession(w)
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
        with self.assertRaises(ValueError):call("save_copy",w.namespace+":document",[])
