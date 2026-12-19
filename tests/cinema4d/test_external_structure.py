import unittest
from capability_registry.external import rows
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32;sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1;self.last=(receiver,args)
        method=next(r["method"] for r in rows() if r["id"]==ident)
        return "verified",{"plugin_at":[5159],"alloc_object":[ResourceArgument(0x40000001)],
            "insert_object":[ResourceArgument(1025)],"remove_element":[ResourceArgument(0x40000002)],"free_object":[]}[method]

class ExternalStructureTests(unittest.TestCase):
    def test_registered_factory_and_distinct_detached_identity(self):
        w=Worker();s=ExternalSession(w)
        doc=w.namespace+":document"
        def call(method,receiver,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        kind=call("plugin_at",doc,[0,0,False])
        detached=call("alloc_object",doc,[kind])
        self.assertEqual(detached,w.namespace+":d1073741825")
        with self.assertRaises(ValueError):call("insert_object",doc,[w.namespace+":e1",None,None,False,True])
        attached=call("insert_object",doc,[detached,None,w.namespace+":e2",False,True])
        self.assertEqual(attached,w.namespace+":e1025")
        self.assertEqual(w.last[1],[ResourceArgument(1073741825),None,ResourceArgument(2),False,True])
        removed=call("remove_element",attached,[])
        self.assertIsNone(call("free_object",doc,[removed]))
        with self.assertRaises(ValueError):call("free_object",doc,["b"*32+":d1073741826"])
