import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1;self.last=(receiver,args)
        method=next(r["method"] for r in rows() if r["id"]==ident)
        return "verified",{"alloc_tag":[ResourceArgument(0x50000001)],"insert_tag":[ResourceArgument(0x20000001)],"free_tag":[]}[method]

class TagFactoryTests(unittest.TestCase):
    def test_native_tag_allocation_and_transfer(self):
        w=Worker();s=ExternalSession(w);doc=w.namespace+":document";obj=w.namespace+":e1"
        def call(method,receiver,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":args})["result"]["value"]
        for symbol in ("Tweights","Trigidbody","Ttexture"):
            owned=call("alloc_tag",doc,[symbol])
            self.assertEqual(w.last[1],[symbol])
            call("free_tag",doc,[owned])
        with self.assertRaises(ValueError):call("alloc_tag",doc,["unknown"])
        detached=call("alloc_tag",doc,[123])
        self.assertEqual(detached,w.namespace+":d1342177281")
        self.assertEqual(call("insert_tag",obj,[detached,None]),w.namespace+":t536870913")
        self.assertEqual(w.last,(1,[ResourceArgument(0x50000001),None]))
        with self.assertRaises(ValueError):call("insert_tag",obj,[detached,w.namespace+":e1"])
        with self.assertRaises(ValueError):call("insert_tag",obj,[w.namespace+":t536870913",None])
        self.assertIsNone(call("free_tag",doc,[detached]))
