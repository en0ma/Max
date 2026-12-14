import json
import threading
import unittest
from dataclasses import replace
from capability_registry.linker import Linker, Route, Context
from capability_registry.dispatcher import Dispatcher, Handler, ProtocolError
CAP="ob:"+"a"*32
SDK="b"*64
BIN="c"*64
CTX=Context(SDK,"fixture",BIN,"s",frozenset({"document"}),
    frozenset({"capability:"+CAP,"effect:write"}),True)
ROUTE=Route(CAP,"fixture","generated_cpp","write",SDK,"fixture",BIN,
    "synthetic-verification","synthetic-review",frozenset({"document"}),frozenset(),True,True)
INV={"capabilities":[{"id":CAP}]}
def request(i="1",value=5):
    return json.dumps({"id":i,"capability":CAP,"effect":"write","arguments":{"value":value}}).encode()
class DispatcherTests(unittest.TestCase):
    def setUp(self):
        self.state=0
        self.ctx=CTX
        self.calls=0
        def execute(args):
            self.calls+=1
            self.state=args["value"]
            return {"value":self.state}
        self.d=Dispatcher(Linker(INV,[ROUTE]),{"fixture":Handler(
            lambda a:set(a)=={"value"} and type(a["value"]) is int,execute,
            lambda a,r:r["value"]==self.state==a["value"])},capacity=2,session_budget=4)
        self.d.open_session("s",lambda:self.ctx)
    def test_verified(self):
        f=self.d.submit("s",request())
        self.assertFalse(f.done())
        self.d.pump()
        self.assertEqual(f.result()["status"],"verified")
        self.assertEqual(self.state,5)
    def test_duplicate(self):
        f=self.d.submit("s",request())
        self.assertEqual(self.d.submit("s",request()).result()["status"],"duplicate_request")
        self.d.pump()
        self.assertEqual(f.result()["status"],"verified")
        self.assertEqual(self.calls,1)
    def test_queue_limit(self):
        self.d.submit("s",request("1")); self.d.submit("s",request("2"))
        self.assertEqual(self.d.submit("s",request("3")).result()["status"],"queue_full")
        self.d.pump()
        f=self.d.submit("s",request("3"))
        self.d.pump()
        self.assertEqual(f.result()["status"],"verified")
    def test_permission_rechecked(self):
        f=self.d.submit("s",request())
        self.ctx=replace(CTX,permissions=frozenset())
        self.d.pump()
        self.assertEqual(f.result()["status"],"no_verified_route")
        self.assertEqual(self.calls,0)
    def test_worker(self):
        fs=[]
        def worker():
            fs.append(self.d.submit("s",request()))
            try: self.d.pump()
            except RuntimeError: fs.append("blocked")
        t=threading.Thread(target=worker); t.start(); t.join()
        self.assertEqual(fs[1],"blocked")
        self.d.pump()
        self.assertEqual(fs[0].result()["status"],"verified")
    def test_bad_json(self):
        for raw in (b'{"id":"a","id":"b"}',b'NaN',b'['*20000,b'{"x":1e999}'):
            with self.assertRaises(ProtocolError): self.d.submit("s",raw)
    def test_invalid_value(self):
        f=self.d.submit("s",request(value="bad")); self.d.pump()
        self.assertEqual(f.result()["status"],"invalid_arguments")
        self.assertEqual(self.calls,0)
    def test_close(self):
        f=self.d.submit("s",request())
        self.d.close_session("s")
        self.assertEqual(f.result()["status"],"session_closed")
        self.assertEqual(self.d.pump(),0)
        with self.assertRaises(ValueError): self.d.open_session("s",lambda:CTX)
    def test_quarantine(self):
        self.d.handlers["fixture"]=Handler(lambda a:True,lambda a:{"value":99},lambda a,r:False)
        f=self.d.submit("s",request()); g=self.d.submit("s",request("2"))
        self.d.pump()
        self.assertEqual(f.result()["status"],"state_uncertain")
        self.assertEqual(g.result()["status"],"session_quarantined")
    def test_canceled(self):
        f=self.d.submit("s",request())
        self.assertTrue(f.cancel())
        self.d.pump()
        self.assertEqual(self.calls,0)
    def test_budget(self):
        for i in range(4):
            self.d.submit("s",request(str(i))); self.d.pump()
        self.assertEqual(self.d.submit("s",request("5")).result()["status"],"session_budget_exhausted")
    def test_reentrant(self):
        self.d.handlers["fixture"]=Handler(lambda a:True,lambda a:self.d.pump(),lambda a,r:True)
        f=self.d.submit("s",request()); self.d.pump()
        self.assertEqual(f.result()["status"],"state_uncertain")
if __name__=="__main__": unittest.main()
