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
