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
        results={"alloc_shader":[ResourceArgument(0x60000001)],"insert_shader":[ResourceArgument(0x30000001)],
                 "alloc_track":[ResourceArgument(0x70000001)],"insert_track":[ResourceArgument(0x34000001)],
                 "track_description":["1000:19:0"],"first_shader":[ResourceArgument(0x30000001)],
                 "first_track":[ResourceArgument(0x34000001)],"shader_down":[ResourceArgument(0x30000002)],"insert_under":[ResourceArgument(0x30000002)],"free_shader":[],"free_track":[]}
        return "verified",results[method]

class NestedFactoryTest(unittest.TestCase):
    def test_shared_native_factory_argument_families(self):
        w=Worker();s=ExternalSession(w);doc=w.namespace+":document";obj=w.namespace+":e1"
        def call(method,receiver,*args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":list(args)})["result"]["value"]
        owned=call("alloc_shader",doc,1011116)
        shader=call("insert_shader",obj,owned,None)
        self.assertEqual(shader,w.namespace+":s805306369")
        self.assertEqual(w.last,(1,[ResourceArgument(0x60000001),None]))
        self.assertEqual(call("first_shader",obj),shader)
        track_owned=call("alloc_track",obj,"1000:19:0")
        track=call("insert_track",obj,track_owned)
        self.assertEqual(track,w.namespace+":a872415233")
        self.assertEqual(call("track_description",track),"1000:19:0")
        self.assertEqual(call("first_track",obj),track)
        for parent in (shader,w.namespace+":t536870913"):
            pending=call("alloc_track",parent,"1000:19:0")
            self.assertEqual(call("insert_track",parent,pending),track)
            self.assertEqual(call("first_track",parent),track)
        with self.assertRaises(ValueError):call("first_track",track)
        with self.assertRaises(ValueError):call("track_description",shader)
        with self.assertRaises(ValueError):call("insert_shader",obj,owned,track)
        with self.assertRaises(ValueError):call("next_shader","b"*32+":s805306369")

    def test_nested_shader_canonical_membership_routes(self):
        w=Worker();s=ExternalSession(w);doc=w.namespace+":document";obj=w.namespace+":e1"
        def call(method,receiver,*args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":list(args)})["result"]["value"]
        owned=call("alloc_shader",doc,1011116)
        root=call("first_shader",obj)
        child=call("insert_under",owned,root)
        self.assertEqual(w.last,(0x60000001,[ResourceArgument(0x30000001)]))
        self.assertEqual(call("shader_down",root),child)
        with self.assertRaises(ValueError):call("insert_under",obj,root)
        with self.assertRaises(ValueError):call("insert_under",owned,"b"*32+":s805306369")
