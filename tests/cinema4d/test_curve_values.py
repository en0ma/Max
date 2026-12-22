import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import RealBufferArgument,TimeArgument,encode_request

class Curves(unittest.TestCase):
    sequence=0
    namespace="b"*32

    def setUp(self):
        self.session=ExternalSession(self)
        self.ids={row["method"]:key for key,row in self.session.rows.items()}

    def exchange_contextual(self,key,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,key,receiver,args)
        self.last=args
        return "verified",[self.reply]

    def call(self,method,*args):
        return self.session.invoke(self.ids[method],{"receiver_id":self.namespace+":a872415233","arguments":list(args)})["result"]["value"]

    def test_exact_keys_and_handles(self):
        self.reply=4.5
        t={"numerator":1,"denominator":48}
        value={"value":4.5,"interpolation":"SPLINE",
               "left":{"time":{"numerator":-1,"denominator":96},"value":-2},
               "right":{"time":{"numerator":1,"denominator":96},"value":2}}
        self.assertEqual(self.call("track_add_key",t,value),4.5)
        self.assertEqual(self.last,[TimeArgument(1,48),4.5,"SPLINE",TimeArgument(-1,96),TimeArgument(1,96),RealBufferArgument((-2.,2.))])
        for mode in ("STEP","LINEAR","SPLINE"):
            self.call("track_add_key",1,{"value":4.5,"interpolation":mode})
            self.assertEqual(self.last,[1,4.5,mode])
        for bad in ({**value,"interpolation":"STEP"},{**value,"left":value["right"]},
                    {"value":0,"interpolation":"DUMMY"},float("nan"),True):
            with self.assertRaises(ValueError):self.call("track_add_key",t,bad)
        for bad in ({"numerator":1,"denominator":0},{"numerator":-1,"denominator":2},True,0.5):
            with self.assertRaises(ValueError):self.call("track_add_key",bad,4.5)
        self.assertEqual(self.sequence,4)

    def test_page_roundtrip(self):
        def read(values):
            self.reply=RealBufferArgument(tuple(map(float,values)))
            return self.call("track_curve",0,1)
        header=[2,0,1,0,1,0]
        key=[1,48,4.5,2,-1,96,-2,1,96,2]
        page=read(header+key)
        self.assertEqual(page["next_offset"],1)
        self.assertEqual(page["keys"][0]["interpolation"],"STEP")
        self.assertEqual(page["keys"][0]["time"],{"numerator":1,"denominator":48})
        self.assertEqual(page["keys"][0]["left"]["value"],-2)
        self.assertFalse(read([0]*6)["curve_present"])
        for invalid in (header,header+key[:-1],header+key+[0],header+[1,0]+key[2:],
                        header+key[:3]+[3]+key[4:],header+key[:-1]+[float("inf")]):
            with self.assertRaises(RuntimeError):read(invalid)
        for bad in ((-1,1),(0,0),(0,257),(False,3)):
            with self.assertRaises(ValueError):self.call("track_curve",*bad)

    def test_replacement_and_inverse(self):
        from host.cinema4d.curve_values import key_buffer
        key=dict(time={"numerator":1,"denominator":48},value=5.,interpolation="LINEAR",
                 left={"time":{"numerator":-1,"denominator":120},"value":-1.},
                 right={"time":{"numerator":1,"denominator":120},"value":1.})
        changed={**key,"value":10.,"interpolation":"STEP"}
        before,after=key_buffer(key),key_buffer(changed)
        self.reply=RealBufferArgument(before.values+after.values)
        receipt=self.call("track_set_key",key,changed)
        self.assertEqual(self.last,[before,after])
        self.assertEqual(receipt,{"before":key,"after":changed})
        self.reply=RealBufferArgument(after.values+before.values)
        self.assertEqual(self.call("track_set_key",receipt["after"],receipt["before"])["after"],key)
        with self.assertRaises(RuntimeError):self.call("track_set_key",key,changed)
        for invalid in (key,{**changed,"time":{"numerator":1,"denominator":24}},
                        {**changed,"value":False},{**changed,"interpolation":"PRIVATE"}):
            with self.assertRaises(ValueError):self.call("track_set_key",key,invalid)
        self.assertEqual(self.sequence,3)

    def test_scene_camera_and_color_channels(self):
        from host.cinema4d.native_wire import ResourceArgument
        def invoke(method,receiver,args):
            return self.session.invoke(self.ids[method],{"receiver_id":self.namespace+":"+receiver,"arguments":args})["result"]["value"]
        self.reply=ResourceArgument(2)
        self.assertEqual(invoke("scene_camera","document",[]),self.namespace+":e2")
        self.reply=ResourceArgument(0)
        self.assertIsNone(invoke("scene_camera","document",[]))
        self.reply=ResourceArgument(0x34000001)
        with self.assertRaises(RuntimeError):invoke("scene_camera","document",[])
        with self.assertRaises(ValueError):invoke("set_scene_camera","document",["x"*32+":e1"])
        self.reply=ResourceArgument(0x70000001)
        for i,component in enumerate("rgb",3):
            invoke("alloc_track","e1",[{"path":"1000:3:0","component":component}])
            self.assertEqual(self.last,["1000:3:0",i])

    def test_switch_camera_and_light_links(self):
        from host.cinema4d.native_wire import ResourceArgument,FlaggedLinksArgument
        def invoke(method,receiver,*args):
            return self.session.invoke(self.ids[method],{"receiver_id":self.namespace+":"+receiver,"arguments":list(args)})["result"]["value"]
        def exchange(key,receiver,args):
            self.sequence+=1
            encode_request(self.sequence,key,receiver,args)
            self.last=args
            return "verified",self.reply
        self.exchange_contextual=exchange
        self.reply=[]
        invoke("set_scene_camera","document",self.namespace+":e3")
        self.assertEqual(self.last,[ResourceArgument(3)])
        invoke("set_scene_camera","document",None)
        self.assertEqual(self.last,[None])
        self.reply=["6000:1000:0|Objects"]
        path=invoke("description_at","e1","ident:LIGHT_EXCLUSION_LIST",0)["path"]
        self.reply=[FlaggedLinksArgument(3,1,((2,5),))]
        links=invoke("parameter_get","e1",path,0)
        links["value"]["items"].append({"receiver_id":self.namespace+":e3","flags":1})
        self.reply=[True]
        self.assertTrue(invoke("parameter_set","e1",path,links,0))
        self.assertEqual(self.last,[path,FlaggedLinksArgument(3,1,((2,5),(3,1))),0])
        self.session.evaluated=True
        with self.assertRaises(ValueError):invoke("set_scene_camera","document",None)

    def test_timeline_edits(self):
        raw=(1.,48.,4.5,2.,-1.,96.,-2.,1.,96.,2.)
        self.reply=RealBufferArgument((1.,0.,1.,0.,1.,0.)+raw)
        key=self.call("track_curve",0,1)["keys"][0]
        target={"numerator":5,"denominator":48}
        self.reply=RealBufferArgument(raw+(5.,)+raw[1:])
        change=self.call("track_move_key",key,target)
        self.assertEqual(change,{"before":key,"after":{**key,"time":target}})
        for bad in ({"numerator":2,"denominator":96},True,{"numerator":1,"denominator":0}):
            with self.assertRaises(ValueError):self.call("track_move_key",key,bad)
        self.reply=RealBufferArgument(raw+(5.,48.,9.)+raw[3:])
        with self.assertRaises(RuntimeError):self.call("track_move_key",key,target)
        self.reply=True
        self.assertTrue(self.call("track_delete_key",key))
        self.assertEqual(self.last,[RealBufferArgument(raw)])
