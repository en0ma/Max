import struct
import unittest
from host.cinema4d.native_wire import encode_request,decode_result,WireReadBackend,HEADER,RESULT_HEADER

class NativeWireTests(unittest.TestCase):
    def test_typed_frames_and_correlation(self):
        ident="ob:"+"ab"+"00"*15
        raw=encode_request(7,ident,42,[-5,1.25])
        self.assertEqual(raw.hex(),"4f42303307000000ab"+"00"*15+"2a0000000200000001fbffffff02000000000000f43f")
        head=RESULT_HEADER.pack(b"OR03",7,bytes.fromhex(ident[3:]),42,0,3)
        response=head+struct.pack("<3d",1,2,3)
        self.assertEqual(decode_result(raw,response),[1.,2.,3.])
        for bad in (response[:-1],response+b"0",response[:4]+b"\0"*4+response[8:],head+struct.pack("<3d",1,2,float("nan"))):
            with self.assertRaises(ValueError):decode_result(raw,bad)
        with self.assertRaises(RuntimeError):decode_result(raw,RESULT_HEADER.pack(b"OR03",7,bytes.fromhex(ident[3:]),42,2,0))
        for v in (2**31,float("inf"),[0,1,False]):
            with self.assertRaises(ValueError):encode_request(1,ident,1,[v])

    def test_owner_bound_backend(self):
        ident="ob:"+"b"*32;namespace="a"*32
        calls=[]
        def exchange(raw):
            calls.append(raw)
            _,seq,signature,receiver,count=HEADER.unpack_from(raw)
            self.assertEqual(count,2)
            self.assertEqual(struct.unpack_from("<BiBd",raw,32),(1,2,2,3.0))
            return RESULT_HEADER.pack(b"OR03",seq,signature,receiver,0,1)+struct.pack("<i",5)
        backend=WireReadBackend(namespace,[{"id":ident,"arguments":["std::int32_t","double"]}],
            lambda kind,resource,signature,args:resource==namespace+":7",exchange)
        self.assertFalse(backend.validate("BaseObject","c"*32+":7",ident,(2,3)))
        self.assertTrue(backend.validate("BaseObject",namespace+":7",ident,(2,3)))
        self.assertEqual(backend.read(ident,namespace+":7",(2,3)),[5])
        self.assertEqual(len(calls),1)
        backend.exchange=lambda raw:b"bad"
        with self.assertRaises(ValueError):backend.read(ident,namespace+":7",(2,3))
        self.assertFalse(backend.validate("BaseObject",namespace+":7",ident,(2,3)))

    def test_managed_object_reads_upgrade_without_changing_broker_contract(self):
        from host.cinema4d import rpc_lab
        RPC=vars(rpc_lab)
        from host.cinema4d.native_wire import managed_request,managed_response
        import math
        count=0
        for op,row in RPC["_SCENE_ROWS"].items():
            if op not in (6,11,13,15,25,37,39,40,41):continue
            raw=RPC["scene_request"](10,op,1)
            native=managed_request(raw,RPC)
            self.assertEqual(native[:4],b"OB03")
            self.assertEqual(native[8:24].hex(),row["id"][3:])
            if "native_scalar_read" in row:
                values=[3];tag=1;fmt="<i"
            elif "native_numeric_read" in row:
                values=[1.]*12;tag=4;fmt="<12d"
            else:
                values=[1.]*3;tag=3;fmt="<3d"
            response=RESULT_HEADER.pack(b"OR03",10,bytes.fromhex(row["id"][3:]),1,0,tag)+struct.pack(fmt,*values)
            legacy=managed_response(raw,native,response,RPC)
            status,result=RPC["scene_response"](raw,legacy)
            self.assertEqual(status,0)
            self.assertTrue(result)
            rejected=RESULT_HEADER.pack(b"OR03",10,bytes.fromhex(row["id"][3:]),1,2,0)
            self.assertEqual(RPC["scene_response"](raw,managed_response(raw,native,rejected,RPC)),(4,(0,0,0)))
            with self.assertRaises(ValueError):managed_response(raw,native,response[:4]+b"\0"*4+response[8:],RPC)
            count+=1
        self.assertEqual(count,9)
        for op,ident in ((38,0),(45,1)):
            raw=RPC["scene_request"](10,op,ident)
            self.assertEqual(managed_request(raw,RPC)[:4],b"OB02")

    def test_managed_container_selectors_use_typed_arguments(self):
        from host.cinema4d import rpc_lab
        RPC=vars(rpc_lab)
        from host.cinema4d.native_wire import managed_request,managed_response
        for op,selector,tag,fmt,value in ((43,2,1,"<i",8),(44,1,2,"<d",100.0)):
            raw=RPC["scene_request"](10,op,1,selector)
            native=managed_request(raw,RPC)
            self.assertEqual(native[:4],b"OB03")
            self.assertEqual(struct.unpack_from("<Bi",native,32),(1,selector))
            response=RESULT_HEADER.pack(b"OR03",10,native[8:24],1,0,tag)+struct.pack(fmt,value)
            legacy=managed_response(raw,native,response,RPC)
            self.assertEqual(RPC["scene_response"](raw,legacy),(0,(value,)))
            wrong=RESULT_HEADER.pack(b"OR03",10,native[8:24],1,0,2 if tag==1 else 1)+struct.pack("<d" if tag==1 else "<i",3)
            with self.assertRaises(ValueError):managed_response(raw,native,wrong,RPC)

    def test_managed_vector_mutations_preserve_exact_units_and_readback(self):
        from host.cinema4d import rpc_lab
        RPC=vars(rpc_lab)
        from host.cinema4d.native_wire import managed_request,managed_response
        for op,wire,values in ((5,(9999,10000,10002),(-1.,0.,2.)),
                               (12,(500,1000,1500),(-.5,0.,.5)),
                               (14,(500,1000,2000),(.5,1.,2.))):
            raw=RPC["scene_request"](10,op,1,*wire)
            native=managed_request(raw,RPC)
            self.assertEqual(native[:4],b"OB03")
            self.assertEqual(HEADER.unpack_from(native)[4],1)
            self.assertEqual(struct.unpack_from("<B3d",native,32),(3,*values))
            head=RESULT_HEADER.pack(b"OR03",10,native[8:24],1,0,3)
            response=head+struct.pack("<3d",*values)
            self.assertEqual(RPC["scene_response"](raw,managed_response(raw,native,response,RPC)),(0,wire))
            with self.assertRaises(ValueError):
                managed_response(raw,native,head+struct.pack("<3d",values[0]+1,values[1],values[2]),RPC)

    def test_matrix_argument_budget(self):
        ident="ob:"+"a"*32
        matrix=list(range(12))
        raw=encode_request(1,ident,1,[matrix])
        self.assertEqual(struct.unpack_from("<B12d",raw,32),(4,*matrix))
        with self.assertRaises(ValueError):encode_request(1,ident,1,[matrix,matrix])
        with self.assertRaises(ValueError):encode_request(1,ident,1,[[0]*11+[float("nan")]])

    def test_text_resource_boolean_and_void_wire_values_are_distinct(self):
        from host.cinema4d.native_wire import ResourceArgument
        ident="ob:"+"a"*32
        raw=encode_request(3,ident,42,[True,ResourceArgument(0x80000001),"asset.id",None])
        self.assertEqual(raw[32:],b"\x05\x01\x06\x01\x00\x00\x80\x07\x08\x00asset.id\x08")
        def result(tag,payload):return RESULT_HEADER.pack(b"OR03",3,bytes.fromhex(ident[3:]),42,0,tag)+payload
        self.assertEqual(decode_result(raw,result(5,b"\1")),[True])
        self.assertEqual(decode_result(raw,result(6,struct.pack("<I",0x80000001))),[ResourceArgument(0x80000001)])
        self.assertEqual(decode_result(raw,result(7,b"\x08\x00asset.id")),["asset.id"])
        self.assertEqual(decode_result(raw,result(8,b"")),[])
        for bad in (result(5,b"\x02"),result(6,b"\0"),result(7,b"\x01\x00\n"),result(8,b"\0")):
            with self.assertRaises(ValueError):decode_result(raw,bad)
        for bad in (ResourceArgument(0),"a"*95,"line\nfeed"):
            with self.assertRaises(ValueError):encode_request(3,ident,42,[bad])

    def test_native_int64_and_resource_arrays_are_explicit_types(self):
        from host.cinema4d.native_wire import Int64Argument,ResourceArrayArgument
        ident="ob:"+"a"*32
        args=[Int64Argument(-(2**63)),ResourceArrayArgument((0x80000001,0x80000002))]
        raw=encode_request(9,ident,42,args)
        self.assertEqual(raw[32:],struct.pack("<BqBBII",9,-(2**63),10,2,0x80000001,0x80000002))
        def receipt(tag,payload):return RESULT_HEADER.pack(b"OR03",9,bytes.fromhex(ident[3:]),42,0,tag)+payload
        self.assertEqual(decode_result(raw,receipt(9,struct.pack("<q",2**63-1))),[Int64Argument(2**63-1)])
        self.assertEqual(decode_result(raw,receipt(10,struct.pack("<BII",2,1,2))),[ResourceArrayArgument((1,2))])
        for bad in (Int64Argument(2**63),Int64Argument(True),ResourceArrayArgument((0,)),ResourceArrayArgument((1,)*17)):
            with self.assertRaises(ValueError):encode_request(9,ident,42,[bad])
        for bad in (receipt(9,b"0"),receipt(10,b"\x01"),receipt(10,struct.pack("<BI",1,0))):
            with self.assertRaises(ValueError):decode_result(raw,bad)

    def test_bounded_bulk_buffers_preserve_exact_types_and_legacy_budget(self):
        from host.cinema4d.native_wire import RealBufferArgument,IndexBufferArgument,BULK_LIMIT
        ident="ob:"+"a"*32
        reals=RealBufferArgument(tuple(float(i) for i in range(BULK_LIMIT)))
        indices=IndexBufferArgument((-2147483648,0,2147483647))
        raw=encode_request(1,ident,2,[reals,indices])
        self.assertGreater(len(raw),32000)
        self.assertEqual(raw[32],14)
        self.assertEqual(struct.unpack_from("<I",raw,33)[0],BULK_LIMIT)
        def receipt(tag,payload):return RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(ident[3:]),2,0,tag)+payload
        self.assertEqual(decode_result(raw,receipt(14,raw[33:37+8*BULK_LIMIT])),[reals])
        self.assertEqual(decode_result(raw,receipt(15,struct.pack("<Iiii",3,*indices.values))),[indices])
        for invalid in (RealBufferArgument((float("nan"),)),RealBufferArgument((True,)),IndexBufferArgument((True,)),
                        IndexBufferArgument((2**31,)),IndexBufferArgument((1,)*(BULK_LIMIT+1))):
            with self.assertRaises(ValueError):encode_request(1,ident,2,[invalid])
        with self.assertRaises(ValueError):encode_request(1,ident,2,[reals,reals])
        with self.assertRaises(ValueError):encode_request(1,ident,2,[indices,[0]*12,[0]*12])
        with self.assertRaises(ValueError):decode_result(raw,receipt(14,struct.pack("<I",1)))
        with self.assertRaises(ValueError):decode_result(raw,receipt(14,struct.pack("<Id",1,float("inf"))))
