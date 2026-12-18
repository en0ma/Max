import unittest
from capability_registry.external import rows
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32;sequence=0;graph_available=True
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        return "verified",{"get_graph":[ResourceArgument(0x80000001)],"graph_root":[ResourceArgument(0x80000002)],
            "graph_child_at":[ResourceArgument(0x80000003)],"graph_get_real":[0.25],"graph_set_real":[True],
            "graph_get_bool":[False],"graph_get_int32":[-10],"graph_set_int32":[True],"graph_set_bool":[True],
            "graph_get_string":["test"],"graph_set_string":[True],
            "graph_get_color":[1.,0.,0.],"graph_set_color":[True],
            "graph_get_vector":[1.,2.,3.],"graph_set_vector":[True],
            "graph_get_matrix":list(map(float,range(12))),"graph_set_matrix":[True],
            "graph_parent":[ResourceArgument(0x80000002)],"graph_node_asset_at":["net.test"],
            "graph_disconnect":[]}[method]

class ExternalGraphTest(unittest.TestCase):
    def test_typed_scope_and_graph_arguments(self):
        worker=Worker();session=ExternalSession(worker)
        def call(method,receiver,args):
            ident=next(r["id"] for r in rows() if r["method"]==method)
            return session.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        graph=call("get_graph",worker.namespace+":e1",["net.maxon.nodespace"])
        self.assertEqual(graph,worker.namespace+":g2147483649")
        root=call("graph_root",graph,[])
        child=call("graph_child_at",root,[0])
        self.assertEqual(call("graph_parent",child,[]),root)
        self.assertEqual(call("graph_node_asset_at",child,[0]),"net.test")
        with self.assertRaises(ValueError):call("graph_node_asset_at",child,[-1])
        self.assertEqual(call("graph_get_real",child,[]),0.25)
        self.assertTrue(call("graph_set_real",child,[1]))
        self.assertEqual(worker.last[2],[1.0])
        for kind,bad in (("string",3),("color",[1,2]),("vector",[1,2,True]),("matrix",[0]*11)):
            item=call("graph_get_"+kind,child,[])
            self.assertTrue(call("graph_set_"+kind,child,[item]))
            with self.assertRaises(ValueError):call("graph_set_"+kind,child,[bad])
        for kind,value,bad in (("bool",False,1),("int32",-10,True)):
            self.assertEqual(call("graph_get_"+kind,child,[]),value)
            self.assertTrue(call("graph_set_"+kind,child,[value]))
            with self.assertRaises(ValueError):call("graph_set_"+kind,child,[bad])
        with self.assertRaises(ValueError):call("graph_set_int32",child,[2**31])
        with self.assertRaises(ValueError):call("graph_disconnect",child,["b"*32+":g2147483650"])
        self.assertIsNone(call("graph_disconnect",child,[root]))
        with self.assertRaises(ValueError):call("graph_set_real",worker.namespace+":e1",[1])
        with self.assertRaises(ValueError):call("graph_set_real","b"*32+":g2147483651",[1])
        with self.assertRaises(ValueError):call("graph_child_at",root,[True])
