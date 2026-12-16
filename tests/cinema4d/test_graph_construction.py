import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    graph_available=True
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        if method=="graph_asset_at":return "verified",["net.maxon.node.test"] if args[0]==0 else []
        return "verified",{"graph_create_empty":[],"graph_add_child":[ResourceArgument(0x80000002)],
            "get_graph":[ResourceArgument(0x80000001)]}[method]

class GraphConstructionTests(unittest.TestCase):
    def test_direct_native_signatures_and_asset_identifiers(self):
        w=Worker();s=ExternalSession(w)
        def call(method,receiver,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        mat=w.namespace+":e1"
        self.assertIsNone(call("graph_create_empty",mat,["net.maxon.nodespace"]))
        graph=call("get_graph",mat,["net.maxon.nodespace"])
        asset=call("graph_asset_at",graph,[0])
        self.assertIsNone(call("graph_asset_at",graph,[1]))
        node=call("graph_add_child",graph,["child1",asset,None])
        self.assertEqual(node,w.namespace+":g2147483650")
        self.assertEqual(w.last,("graph_add_child",2147483649,["child1",asset,None]))
        for bad in (["",asset,None],["a/b",asset,None],["n",asset,{}]):
            with self.assertRaises(ValueError):call("graph_add_child",graph,bad)
        s.evaluated=True
        with self.assertRaises(ValueError):call("graph_add_child",graph,["child2",asset,None])
        with self.assertRaises(ValueError):call("graph_create_empty",mat,["net.maxon.nodespace"])
