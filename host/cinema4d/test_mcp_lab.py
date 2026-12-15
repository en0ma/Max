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
    def test_bad_native_response_cannot_pass_mcp(self):
        report=rpc.run_exchange(lambda raw:b"bad",sys.executable,mcp_info={"host":"fixture","version":1,"pid":123})
        self.assertFalse(report["verified"])
        self.assertEqual(report["batches"],0)
if __name__=="__main__": unittest.main()
