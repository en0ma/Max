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
