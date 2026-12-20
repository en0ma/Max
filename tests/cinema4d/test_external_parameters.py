import unittest
from host.cinema4d.external_session import ExternalSession
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1
        method=next(r["method"] for r in rows() if r["id"]==ident)
        self.last=(method,receiver,args)
        return "verified",{"description_at":["1000:19:0|Radius"],"parameter_get":[10.0],"parameter_set":[True]}[method]

class ExternalParameterTests(unittest.TestCase):
    def test_parameter_is_native_typed_value_not_a_feature_wrapper(self):
        w=Worker();s=ExternalSession(w)
        def call(method,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":w.namespace+":e1","arguments":args})["result"]["value"]
        path=call("description_at",[0,0])["path"]
        self.assertEqual(path,"1000:19:0")
        self.assertEqual(call("parameter_get",[path,0]),{"kind":"real","value":10.0})
        self.assertTrue(call("parameter_set",[path,{"kind":"real","value":20},0]))
        self.assertEqual(w.last,("parameter_set",1,[path,20.0,0]))
        for bad in (["bad",{"kind":"real","value":1},0],[path,{"kind":"real","value":True},0],
                    [path,{"kind":"bool","value":1},0],[path,{"kind":"int32","value":2**31},0],
                    [path,{"kind":"text","value":"x"},1]):
            with self.assertRaises(ValueError):call("parameter_set",bad)
        s.evaluated=True
        with self.assertRaises(ValueError):call("parameter_set",[path,{"kind":"real","value":20},0])

    def test_multipass_type_selector_is_read_only_and_render_scoped(self):
        worker = Worker()
        session = ExternalSession(worker)
        get = next(r['id'] for r in session.rows.values() if r['method'] == 'parameter_get')
        put = next(r['id'] for r in session.rows.values() if r['method'] == 'parameter_set')
        receiver = worker.namespace + ':r268435458'
        request = {'receiver_id': receiver, 'arguments': ['MULTIPASSOBJECT_TYPE', 0]}
        session.invoke(get, request)
        self.assertEqual(worker.last, ('parameter_get', 268435458, ['MULTIPASSOBJECT_TYPE', 0]))
        before = worker.sequence
        for bad in (
            {'receiver_id': worker.namespace + ':e1', 'arguments': ['MULTIPASSOBJECT_TYPE', 0]},
            {'receiver_id': receiver, 'arguments': ['MULTIPASSOBJECT_OTHER', 0]},
            {'receiver_id': receiver, 'arguments': ['MULTIPASSOBJECT_TYPE', 1]},
        ):
            with self.assertRaises(ValueError):
                session.invoke(get, bad)
        with self.assertRaises(ValueError):
            session.invoke(put, {'receiver_id': receiver,
                'arguments': ['MULTIPASSOBJECT_TYPE', {'kind': 'int32', 'value': 1}, 0]})
        self.assertEqual(worker.sequence, before)

    def test_extended_parameter_values(self):
        from host.cinema4d.native_wire import TimeArgument,Int64Argument,encode_request,decode_result,RESULT_HEADER
        import struct
        self.assertTrue(ExternalSession.valid_parameter({"kind":"int64","value":"9223372036854775807"}))
        self.assertFalse(ExternalSession.valid_parameter({"kind":"int64","value":"9223372036854775808"}))
        self.assertTrue(ExternalSession.valid_parameter({"kind":"matrix","value":[0]*12}))
        self.assertFalse(ExternalSession.valid_parameter({"kind":"time","value":{"numerator":1,"denominator":0}}))
        value={"kind":"time","value":{"numerator":1,"denominator":24}}
        self.assertTrue(ExternalSession.valid_parameter(value))
        self.assertEqual(ExternalSession.encode_parameter(value),TimeArgument(1,24))
        self.assertEqual(ExternalSession.encode_parameter({"kind":"int64","value":"-9223372036854775808"}),Int64Argument(-(2**63)))
        ident="ob:"+"a"*32
        req=encode_request(1,ident,1,[TimeArgument(1,24)])
        self.assertEqual(req[32:],struct.pack("<B2d",11,1,24))
        header=RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(ident[3:]),1,0,11)
        self.assertEqual(decode_result(req,header+struct.pack("<2d",1,24)),[TimeArgument(1,24)])
        with self.assertRaises(ValueError):decode_result(req,header+struct.pack("<2d",1,0))


    def test_authored_utf8_is_not_an_sdk_identifier(self):
        from host.cinema4d.native_wire import Utf8Argument,encode_request,decode_result,RESULT_HEADER
        import struct
        item={"kind":"text","value":"Àṣẹ 日本語 🌍"}
        self.assertTrue(ExternalSession.valid_parameter(item))
        self.assertEqual(ExternalSession.encode_parameter(item),Utf8Argument(item["value"]))
        ident="ob:"+"b"*32;raw=encode_request(1,ident,1,[Utf8Argument(item["value"])])
        encoded=item["value"].encode("utf-8")
        self.assertEqual(raw[32:],struct.pack("<BH",12,len(encoded))+encoded)
        header=RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(ident[3:]),1,0,12)
        self.assertEqual(decode_result(raw,header+struct.pack("<H",len(encoded))+encoded),[Utf8Argument(item["value"])])
        for value in ("\0","é"*48,"\ud800"):
            with self.assertRaises(ValueError):encode_request(1,ident,1,[Utf8Argument(value)])
        with self.assertRaises(ValueError):encode_request(1,ident,1,[item["value"]])
        with self.assertRaises(ValueError):decode_result(raw,header+b"\x02\x00\xc0\x80")

    def test_flagged_link_codec(self):
        from host.cinema4d.native_wire import FlaggedLinksArgument,encode_request,decode_result,RESULT_HEADER
        import struct
        ns="a"*32
        item={"kind":"flagged_links","value":{"flag_count":3,"default_flags":1,"items":[{"receiver_id":ns+":e2","flags":5}]}}
        s=ExternalSession(Worker())
        self.assertTrue(s.valid_parameter(item))
        arg=s.encode_scoped_parameter(item)
        self.assertEqual(arg,FlaggedLinksArgument(3,1,((2,5),)))
        ident="ob:"+"c"*32
        raw=encode_request(1,ident,1,[arg])
        payload=struct.pack("<BiiIi",1,3,1,2,5)
        self.assertEqual(raw[32:],b"\x0d"+payload)
        header=RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(ident[3:]),1,0,13)
        self.assertEqual(decode_result(raw,header+payload),[arg])
        with self.assertRaises(ValueError):decode_result(raw,header+payload[:-1])
        with self.assertRaises(ValueError):encode_request(1,ident,1,[FlaggedLinksArgument(3,1,((2,1),(2,2)))])
        item["value"]["items"][0]["receiver_id"]="b"*32+":e2"
        with self.assertRaises(ValueError):s.encode_scoped_parameter(item)

class MetadataTests(unittest.TestCase):
    def test_live_metadata_and_legacy_projection(self):
        from host.cinema4d.native_wire import RealBufferArgument,encode_request
        worker=Worker()
        session=ExternalSession(worker)
        ident=next(r["id"] for r in session.rows.values() if r["method"]=="description_at")
        path="1000:23:0/1001:19:0"
        def call(selector):
            return session.invoke(ident,{"receiver_id":worker.namespace+":e1","arguments":[selector,0]})["result"]["value"]
        def exchange(key,receiver,args):
            self.assertEqual(args,[path,0])
            encode_request(1,key,receiver,args)
            return "verified",worker.reply
        worker.exchange_contextual=exchange
        data=(1,19,1,1,5,1,2,1,0,1,1,0,1,-10,1,50,1,0.25,3,-2,0,7)
        worker.reply=[RealBufferArgument(tuple(map(float,data)))]
        self.assertEqual(call({"metadata":path}),dict(path=path,dtype=19,enabled=True,unit=5,animation=2,
            editable=False,minimum_exclusive=True,maximum_exclusive=None,minimum=-10,maximum=50,step=0.25,cycle_ids=[-2,0,7]))
        worker.reply=[]
        self.assertIsNone(call({"metadata":path}))
        for invalid in ({"metadata":"bad"},{"metadata":path,"identifier_at":1},{"metadata":False}):
            with self.assertRaises(ValueError):call(invalid)

    def test_metadata_shape_and_type_checks(self):
        from host.cinema4d.property_metadata import decode_metadata
        from host.cinema4d.native_wire import RealBufferArgument
        def decode(values):
            return decode_metadata("1:23:0",[RealBufferArgument(tuple(map(float,values)))])
        data=[1,23,0,0,0,0,0,0,3,1,2,3,0,0,-1]
        self.assertEqual(decode(data)["minimum"],[1,2,3])
        extended=decode([2,*data[1:-1],1,-5,1,10,3,1,2,3,-1])
        self.assertEqual(extended["default"],[1,2,3])
        self.assertEqual((extended["slider_minimum"],extended["slider_maximum"]),(-5,10))
        self.assertIsNone(decode(data)["cycle_ids"])
        for bad in (data[:-1],data+[1],[2]+data[1:],[1,19]+data[2:],data[:-1]+[2,4,4],
                    data[:-1]+[1,1.5],data[:8]+[2]+data[9:],data[:9]+[float("nan")]+data[10:]):
            with self.assertRaises(RuntimeError):decode(bad)
