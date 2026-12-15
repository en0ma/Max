"""Actual MCP SDK stdio/client and socket test with a license-free native fixture."""
import sys
import threading
import unittest
from host.cinema4d import rpc_lab as rpc

class MCPLabTests(unittest.TestCase):
    def test_mcp_client_discovers_and_calls_native_routes(self):
        owner=threading.get_ident()
        calls=[]
        def fixture(raw):
            self.assertEqual(threading.get_ident(),owner)
            calls.append(raw)
            if len(calls)==1:
                return rpc.RES.pack(rpc.MAGIC,1,0,200,200,200)
            _,_,_,*values=rpc.REQ.unpack(raw[:rpc.REQ.size])
            self.assertEqual(values[:3],[200,200,200])
            return rpc.RES.pack(rpc.MAGIC,1,0,*values[3:])+rpc.RES.pack(rpc.MAGIC,2,0,*values[3:])
        report=rpc.run_exchange(fixture,sys.executable,mcp_info={"host":"fixture","version":2027101,"pid":123})
        self.assertTrue(report["verified"],report)
        self.assertTrue(report["auth_rejected"])
        self.assertEqual(report["batches"],2)
        self.assertEqual(len(calls),2)
        self.assertEqual(report["client_stage"],"complete")
        self.assertEqual(report["client_exit_code"],0)
    def test_bad_native_response_cannot_pass_mcp(self):
        calls=[]
        def broken(raw):
            calls.append(raw)
            return b"bad"
        report=rpc.run_exchange(broken,sys.executable,mcp_info={"host":"fixture","version":1,"pid":123})
        self.assertFalse(report["verified"])
        self.assertEqual(report["batches"],0)
        self.assertEqual(len(calls),1,report)
        self.assertTrue(report["auth_rejected"],report)
        self.assertEqual(report["client_stage"],"native_read")
    def test_safe_child_environment_and_trace(self):
        env=rpc.child_environment({"APPDATA":"fixture","LOCALAPPDATA":"fixture","PATH":"fixture","MAXON_PASSWORD":"secret","GITHUB_TOKEN":"secret","OMNI_MCP_SESSION":"secret"})
        self.assertEqual(set(env),{"APPDATA","LOCALAPPDATA","PATH"})
        data=rpc.child_diagnostics(b"OMNI_STAGE initialize\nOMNI_ERROR ValueError\nOMNI_ERROR secret\nOMNI_STAGE secret\nsecret")
        self.assertEqual(data,{"client_stage":"initialize","client_error_type":"ValueError"})
    def test_city_mcp_native_fixture(self):
        calls=[]
        def fixture(raw):
            calls.append(raw)
            layout=rpc.city_layout(raw)
            return rpc.RES.pack(rpc.MAGIC,1,0,len(layout),sum(h for _,h,_,_ in layout),max(h for _,h,_,_ in layout))
        report=rpc.run_exchange(fixture,sys.executable,mcp_info={"host":"fixture","version":1,"pid":123},city=True)
        self.assertTrue(report["verified"],report)
        self.assertEqual(report["batches"],1)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(rpc.city_layout(calls[0])),36)
    def test_city_contract_bounds(self):
        for args in ((9,6,200,100,400,1),(6,6,0,100,400,1),(6,6,200,100,0,1),(6,6,200,100,400,65536)):
            with self.assertRaises(ValueError): rpc.city_request(*args)
        raw=rpc.city_request(2,2,200,100,400,0)
        self.assertEqual(rpc.city_layout(raw),[(0,100,0,120),(200,173,0,120),(0,265,200,120),(200,338,200,120)])
        with self.assertRaises(ValueError): rpc.city_response(raw,rpc.RES.pack(rpc.MAGIC,1,0,4,1,1))
if __name__=="__main__": unittest.main()
