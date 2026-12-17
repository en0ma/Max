import unittest

from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import IndexBufferArgument,RealBufferArgument,ResourceArgument,encode_request


class NativeExtensions(unittest.TestCase):
    namespace="f"*32
    sequence=0

    def setUp(self):
        self.session=ExternalSession(self)
        self.methods={r["method"]:key for key,r in self.session.rows.items()}

    def exchange_contextual(self,key,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,key,receiver,args)
        self.last=args
        return "verified",self.reply

    def invoke(self,method,receiver,*values):
        row=self.session.rows[self.methods[method]]
        request={"receiver_id":self.namespace+":"+receiver,"arguments":list(values)}
        result=self.session.invoke(row["id"],request)["result"]
        try:from jsonschema import validate
        except ImportError:pass
        else:
            validate(request,row["input_schema"])
            validate(result,row["output_schema"])
        return result["value"]

    def test_camera_and_shader(self):
        self.reply=[ResourceArgument(2)]
        camera=self.invoke("take_camera","document",1)
        self.assertEqual(camera,self.namespace+":e2")
        self.reply=[]
        self.invoke("set_take_camera","document",2,camera)
        self.assertEqual(self.last,[2,ResourceArgument(2)])
        self.invoke("set_take_camera","document",1,None)
        with self.assertRaises(ValueError):self.invoke("take_camera","document",1024)
        self.reply=[ResourceArgument(0x30000001)]
        link=self.invoke("parameter_get","e1","10:133:0",0)
        self.assertEqual(link,{"kind":"shader_link","value":self.namespace+":s805306369"})
        self.reply=[True]
        self.invoke("parameter_set","e1","10:133:0",link,0)
        self.assertEqual(self.last[1],ResourceArgument(0x30000001))
        with self.assertRaises(ValueError):
            self.invoke("parameter_set","e1","10:133:0",{**link,"value":"a"*32+":s805306369"},0)

    def test_typed_curves(self):
        for kind,fields,value in (("int32",[42,-1],42),("real",[2.5,-2],2.5),("vector",[1,-3,2,3],[1,2,3]),
                                  ("time",[1,-4,5],{"numerator":1,"denominator":5})):
            raw=tuple(map(float,[1,24,*fields]+[0]*(8-len(fields))))
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            self.assertEqual((key["kind"],key["value"]),(kind,value))
            self.reply=[RealBufferArgument(raw+(3.,)+raw[1:])]
            target={"numerator":3,"denominator":24}
            receipt=self.invoke("track_move_key","a872415233",key,target)
            self.assertEqual(receipt["after"],{**key,"time":target})
            self.reply=[True]
            self.invoke("track_delete_key","a872415233",key)
            self.assertEqual(self.last,[RealBufferArgument(raw)])
        with self.assertRaises(ValueError):self.invoke("track_delete_key","a872415233",{**key,"kind":"opaque"})

    def test_array_slices(self):
        for family,raw in (("spline_segment",[4,1]),("spline_tangent",[1.,2.,3.,-1.,-2.,-3.]),
                           ("mesh_uv",[0.]*12),("mesh_weight",[0.75])):
            codec=IndexBufferArgument if family=="spline_segment" else RealBufferArgument
            self.reply=[codec(tuple(raw))]
            self.assertEqual(self.invoke(family+"_slice","e1",70000,1),raw)
            self.reply=[True]
            self.assertTrue(self.invoke(family+"_write","e1",70000,raw))
            self.assertEqual(self.last,[70000,codec(tuple(raw))])
        for family,raw in (("spline_segment",[2,1]),("spline_tangent",[0]*5),("mesh_uv",[0]*11),
                           ("mesh_weight",[1.01]),("mesh_weight",[True])):
            with self.assertRaises(ValueError):self.invoke(family+"_write","e1",0,raw)

    def test_conversion_pages(self):
        self.reply=[70001]
        for command,source,dest in (("MCOMMAND_SELECTPOINTTOPOLY","point","polygon"),
                                    ("MCOMMAND_SELECTPOLYTOPOINT","polygon","point")):
            result=self.invoke("modeling_command","e1",command,source,[1,2,3],{})
            self.assertEqual(result,{"count":70001,"mode":dest})
            with self.assertRaises(ValueError):self.invoke("modeling_command","e1",command,dest,[1],{})

    def test_render_properties(self):
        self.reply=[ResourceArgument(0x10000001)]
        settings=self.invoke("active_render_data","document")
        self.assertEqual(settings,self.namespace+":r268435457")
        self.reply=[ResourceArgument(0x10000002)]
        self.assertEqual(self.invoke("first_video_post","r268435457"),self.namespace+":r268435458")
        self.reply=[ResourceArgument(0)]
        self.assertIsNone(self.invoke("next_video_post","r268435458"))
        self.reply=[True]
        self.assertTrue(self.invoke("parameter_set","r268435458","10:19:0",{"kind":"real","value":4.},0))
        with self.assertRaises(ValueError):self.invoke("mesh_point_count","r268435458")
        with self.assertRaises(ValueError):self.invoke("parameter_get","r268435969","10:19:0",0)

    def test_variable_data_key_widths(self):
        encoded=list("こんにちは".encode())
        for kind,fields,value in (("matrix",[0,-6,*range(1,12)],list(range(12))),
                                  ("text",[len(encoded),-7,*encoded],"こんにちは"),
                                  ("text",[0,-7],""),
                                  ("int64",[2**31,-5,0,0,0,0,0,0],str(-2**63))):
            raw=tuple(map(float,[1,24,*fields]))
            self.reply=[RealBufferArgument((1.,0.,1.,0.,0.,0.)+raw)]
            key=self.invoke("track_curve","a872415233",0,1)["keys"][0]
            self.assertEqual(key["value"],value)
            self.assertEqual(key["kind"],kind)
            self.reply=[RealBufferArgument(raw+(2.,24.)+raw[2:])]
            self.invoke("track_move_key","a872415233",key,{"numerator":2,"denominator":24})
            self.assertEqual(self.last[0].values,raw)
        for fields in ([2,-7,65],[1,-7,255],[0,-6,1],[2**32,-5,0,0,0,0,0,0]):
            self.reply=[RealBufferArgument(tuple(map(float,[1,0,1,0,0,0,1,24,*fields])))]
            with self.assertRaises(RuntimeError):self.invoke("track_curve","a872415233",0,1)

    def test_inherited_editor_camera(self):
        self.reply=[IndexBufferArgument((0,0x1fffffff))]
        effective=self.invoke("effective_take_camera","document",2)
        self.assertEqual(effective,{"camera":self.namespace+":editor","source_take":0})
        self.reply=[ResourceArgument(0x1fffffff)]
        self.assertEqual(self.invoke("take_camera","document",0),effective["camera"])
        self.reply=[]
        self.invoke("set_take_camera","document",1,effective["camera"])
        self.assertEqual(self.last,[1,ResourceArgument(0x1fffffff)])
        self.reply=[IndexBufferArgument((3,1))]
        with self.assertRaises(RuntimeError):self.invoke("effective_take_camera","document",2)
