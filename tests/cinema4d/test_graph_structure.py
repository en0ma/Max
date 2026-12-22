import unittest
from capability_registry.external import rows
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument,ResourceArrayArgument

class Worker:
    namespace="a"*32
    graph_available=True
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1;self.last=(receiver,args)
        method=next(r["method"] for r in rows() if r["id"]==ident)
        return "verified",[ResourceArgument(0x80000004)] if method=="graph_group" else []

class GraphStructureTests(unittest.TestCase):
    def test_group_selection_uses_scoped_resource_array(self):
        w=Worker();s=ExternalSession(w)
        graph=w.namespace+":g2147483649";a=w.namespace+":g2147483650";b=w.namespace+":g2147483651"
        def call(method,receiver,args):
            ident=next(r["id"] for r in rows() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        self.assertEqual(call("graph_group",graph,[None,"group",[a,b]]),w.namespace+":g2147483652")
        self.assertEqual(w.last[1],[None,"group",ResourceArrayArgument((2147483650,2147483651))])
        for invalid in ([a,a],[a,"b"*32+":g2147483651"],[],[2147483650]):
            with self.assertRaises(ValueError):call("graph_group",graph,[None,"group",invalid])
        self.assertIsNone(call("graph_remove",a,[]))
        s.evaluated=True
        with self.assertRaises(ValueError):call("graph_remove",a,[])
