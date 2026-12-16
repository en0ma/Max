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
                 "first_track":[ResourceArgument(0x34000001)],"free_shader":[],"free_track":[]}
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
        with self.assertRaises(ValueError):call("track_description",shader)
        with self.assertRaises(ValueError):call("insert_shader",obj,owned,track)
        with self.assertRaises(ValueError):call("next_shader","b"*32+":s805306369")

class AnimationWorker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        from host.cinema4d.native_wire import TimeArgument
        self.sequence+=1
        self.last=(receiver,args)
        method=next(r["method"] for r in rows() if r["id"]==ident)
        results={"track_curve":[ResourceArgument(0x38000001)],
                 "curve_count":[1],"curve_key":[ResourceArgument(0x3c000001)],
                 "key_time":[TimeArgument(1,24)],"key_value":[1.5],
                 "key_interpolation":[1],"curve_add_key":[ResourceArgument(0x3c000002)],
                 "key_set_value":[]}
        return "verified",results[method]

class AnimationCodecTest(unittest.TestCase):
    def test_exact_scoped_native_animation_calls(self):
        from host.cinema4d.native_wire import TimeArgument
        w=AnimationWorker();s=ExternalSession(w)
        track=w.namespace+":a872415233"
        def call(method,receiver,*args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":receiver,"arguments":list(args)})["result"]["value"]
        curve=call("track_curve",track,0,False)
        self.assertEqual(curve,w.namespace+":c939524097")
        self.assertEqual(call("curve_count",curve),1)
        key=call("curve_key",curve,0)
        self.assertEqual(key,w.namespace+":k1006632961")
        self.assertEqual(call("key_time",key),{"numerator":1,"denominator":24})
        self.assertEqual(call("key_value",key),1.5)
        self.assertEqual(call("key_interpolation",key),1)
        self.assertEqual(call("curve_add_key",curve,{"numerator":2,"denominator":24},None,False,False),w.namespace+":k1006632962")
        self.assertEqual(w.last,(0x38000001,[TimeArgument(2,24),None,False,False]))
        self.assertIsNone(call("key_set_value",key,curve,3.25))
        self.assertEqual(w.last,(0x3c000001,[ResourceArgument(0x38000001),3.25]))
        before=w.sequence
        for method,receiver,args in [
            ("track_curve",track,[0,True]),("track_curve",track,[True,False]),
            ("curve_count",key,[]),("key_value",curve,[]),
            ("key_set_value",key,[track,1.0]),
            ("curve_add_key",curve,[{"numerator":1,"denominator":0},None,False,False]),
            ("curve_add_key",curve,[{"numerator":1,"denominator":24},None,False,True]),
            ("curve_key","b"*32+":c939524097",[0]),
        ]:
            with self.assertRaises(ValueError):call(method,receiver,*args)
        self.assertEqual(w.sequence,before)
        s.evaluated=True
        with self.assertRaises(ValueError):call("key_set_value",key,curve,2.0)

    def test_wrong_animation_receipt_family_fails_closed(self):
        w=AnimationWorker();s=ExternalSession(w)
        w.exchange_contextual=lambda *args:("verified",[ResourceArgument(0x34000001)])
        ident=next(r["id"] for r in s.rows.values() if r["method"]=="track_curve")
        with self.assertRaises(RuntimeError):
            s.invoke(ident,{"receiver_id":w.namespace+":a872415233","arguments":[0,False]})
