import unittest
from capability_registry.external import rows
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32;sequence=0;graph_available=True
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        self.last=(receiver,args)
        method=next(r["method"] for r in rows() if r["id"]==ident)
        return "verified",{"graph_connectable":[True],"graph_connect":[],"graph_wires":[1]}[method]

class ConnectionTests(unittest.TestCase):
    def test_graph_arguments_are_scoped_resources_not_integer_addresses(self):
        w=Worker();s=ExternalSession(w)
        a=w.namespace+":g2147483649";b=w.namespace+":g2147483650"
        def call(method,args):
            ident=next(r["id"] for r in rows() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":a,"arguments":args})["result"]["value"]
        self.assertTrue(call("graph_connectable",[b]))
        self.assertIsNone(call("graph_connect",[b,0,False]))
        self.assertEqual(w.last,(2147483649,[ResourceArgument(2147483650),0,False]))
        self.assertEqual(call("graph_wires",[b]),1)
        for mode in (1,2,3):self.assertIsNone(call("graph_connect",[b,mode,False]))
        for bad in ([2147483650,0,False],["b"*32+":g2147483650",0,False],[b,4,False],[b,0,True]):
            with self.assertRaises(ValueError):call("graph_connect",bad)
