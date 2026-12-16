import unittest
from capability_registry.contextual import rows
from host.cinema4d.contextual_session import ContextualSession
from host.cinema4d.native_wire import ResourceArgument

class Worker:
    namespace="a"*32;nonce="b"*32;sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1;self.last=(ident,receiver,args)
        result_type=next(r["result_type"] for r in rows() if r["id"]==ident)
        return "verified",[ResourceArgument(self.sequence if result_type=="material_resource" else 0x80000001)]

class FactoryTests(unittest.TestCase):
    def test_typed_factory_families(self):
        w=Worker();s=ContextualSession(w)
        def call(cls,method,args):
            ident=next(r["id"] for r in s.rows.values() if r["signature"].startswith(cls+"::"+method+"("))
            return s.invoke(ident,{"receiver_id":w.namespace+":document","arguments":args})["result"]["value"]
        self.assertEqual(call("PolygonObject","Alloc",[3,1]),w.nonce+":r2147483649")
        self.assertEqual(call("SplineObject","Alloc",[2,0]),w.nonce+":r2147483649")
        handle=call("BaseMaterial","Alloc",[5703])
        self.assertEqual(call("BaseDocument","InsertMaterial",[handle,None,False]),w.namespace+":m4")
        self.assertEqual(w.last[2],[ResourceArgument(2147483649),None,False])
        with self.assertRaises(ValueError):call("SplineObject","Alloc",[2,1])
        with self.assertRaises(ValueError):call("BaseDocument","InsertMaterial",[w.namespace+":m4",None,False])
