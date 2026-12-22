"""License-free real socket/process tests. The owner endpoint is a fixture."""
import sys
import threading
import unittest
from host.cinema4d import rpc_lab as rpc

class RPCLabTests(unittest.TestCase):
    def test_diagnostics_only_export_reviewed_capability_names(self):
        report=rpc.child_diagnostics(b'OMNI_CAPABILITY get_stored_float\nOMNI_TOOL_ERROR native_rejection\n')
        self.assertEqual(report['client_capability'],'get_stored_float')
        self.assertEqual(report['tool_error_category'],'native_rejection')
        for raw in (b'OMNI_CAPABILITY arbitrary_private_sdk_text\n',b'private SDK exception details\n'):
            self.assertNotIn('client_capability',rpc.child_diagnostics(raw))

    def test_cross_process_roundtrip_and_auth_rejection(self):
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
        report=rpc.run_exchange(fixture,sys.executable)
        self.assertTrue(report["verified"],report)
        self.assertTrue(report["auth_rejected"])
        self.assertEqual(report["batches"],2)
        self.assertEqual(len(calls),2)
        self.assertNotEqual(report["client_pid"],__import__("os").getpid())
    def test_invalid_native_response_fails(self):
        report=rpc.run_exchange(lambda raw: b"bad",sys.executable)
        self.assertFalse(report["verified"])
        self.assertEqual(report["batches"],0)
    def test_invalid_batch_rejected(self):
        for raw,index in ((b"",0),(rpc.read(2),0),(rpc.read(1)*2,1),
                          (rpc.REQ.pack(rpc.MAGIC,1,2,0,1,1,2,2,2)+rpc.read(2),1)):
            with self.assertRaises(ValueError): rpc.validate_batch(raw,index)
    def test_stale_or_malformed_response_rejected(self):
        for raw in (rpc.RES.pack(rpc.MAGIC,1,4,0,0,0),rpc.RES.pack(rpc.MAGIC,2,0,1,2,3),b""):
            with self.assertRaises(ValueError): rpc.parse_response(raw,1)
if __name__=="__main__": unittest.main()
