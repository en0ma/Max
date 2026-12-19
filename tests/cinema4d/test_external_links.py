import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.external import rows

class Worker:
    namespace="a"*32
    sequence=0
    def exchange_contextual(self,ident,receiver,args):
        self.sequence+=1;self.last=args
        method=next(r["method"] for r in rows() if r["id"]==ident)
        return "verified",[ResourceArgument(2)] if method=="parameter_get" else [True]

class LinkTests(unittest.TestCase):
    def test_scope_checked_link_and_null(self):
        w=Worker();s=ExternalSession(w)
        def call(method,args):
            ident=next(r["id"] for r in s.rows.values() if r["method"]==method)
            return s.invoke(ident,{"receiver_id":w.namespace+":e1","arguments":args})["result"]["value"]
        path="1000:133:0"
        value=call("parameter_get",[path,0])
        self.assertEqual(value,{"kind":"link","value":w.namespace+":e2"})
        self.assertTrue(call("parameter_set",[path,value,0]))
        self.assertEqual(w.last,[path,ResourceArgument(2),0])
        self.assertTrue(call("parameter_set",[path,{"kind":"link","value":None},0]))
        self.assertEqual(w.last,[path,None,0])
        for bad in ("b"*32+":e2",w.namespace+":t536870913",2):
            with self.assertRaises(ValueError):call("parameter_set",[path,{"kind":"link","value":bad},0])
