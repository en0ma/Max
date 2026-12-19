import os
import struct
import subprocess
import unittest
from capability_registry.scratch_ipc import read,write,exchange,REQUEST,RESPONSE,MAGIC

class ProtocolTests(unittest.TestCase):
    def test_frame_sizes(self):
        self.assertEqual(REQUEST.size,36)
        self.assertEqual(RESPONSE.size,24)
        self.assertEqual(REQUEST.unpack(read(1)),(MAGIC,1,1,0,0,0,0,0,0))
    def test_invalid_input(self):
        for bad in ((0,2,3),(1,2,10001),(True,2,3),(1.5,2,3)):
            with self.assertRaises(ValueError): write(1,(1,2,3),bad)

@unittest.skipUnless(os.environ.get("OMNI_SCRATCH_HOST"),"requires compiled native fixture")
class NativeIPCTests(unittest.TestCase):
    def run_frames(self,*frames):
        return exchange(os.environ["OMNI_SCRATCH_HOST"],frames)
    def test_roundtrip(self):
        result=self.run_frames(read(1),write(2,(200,200,200),(20,30,40)),read(3))
        self.assertEqual([r["status"] for r in result],["ok"]*3)
        self.assertEqual(result[0]["dimensions"],(200,200,200))
        self.assertEqual(result[2]["dimensions"],(20,30,40))
    def test_stale_and_duplicate(self):
        result=self.run_frames(write(1,(1,2,3),(20,30,40)),read(1),read(2))
        self.assertEqual([r["status"] for r in result],["stale","sequence","ok"])
        self.assertEqual(result[2]["dimensions"],(200,200,200))
    def test_malformed(self):
        bad=b"XXXX"+read(1)[4:]
        result=self.run_frames(bad,read(1))
        self.assertEqual([r["status"] for r in result],["malformed","ok"])
    def test_unknown_opcode_and_range(self):
        bad=REQUEST.pack(MAGIC,1,99,0,0,0,0,0,0)
        invalid=REQUEST.pack(MAGIC,2,2,200,200,200,0,10,20)
        result=self.run_frames(bad,invalid,read(3))
        self.assertEqual([r["status"] for r in result],["invalid","invalid","ok"])
        self.assertEqual(result[2]["dimensions"],(200,200,200))
    def test_partial_frame(self):
        r=subprocess.run([os.environ["OMNI_SCRATCH_HOST"]],input=read(1)[:-1],
                         capture_output=True,timeout=5)
        self.assertEqual(r.returncode,2)
        self.assertEqual(r.stdout,b"")
if __name__=="__main__": unittest.main()
