import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d.sessions import Checkpoints,restore_expected,SceneSessions,verify_managed_sessions
from host.cinema4d import rpc_lab as rpc
import copy

class FixtureScene:
    def __init__(self,nonce,plugin_id,**kwargs):
        self.__dict__.update(kwargs)
        self.seq=0; self.closed=False; self.transaction=None; self.expected={}; self.materials={}
        self.doc=object(); self.c4d=SimpleNamespace(documents=SimpleNamespace(KillDocument=lambda doc:None))
    @classmethod
    def resume(cls,nonce,plugin_id,checkpoint,**kwargs):
        s=cls(nonce,plugin_id,**kwargs)
        s.seq=checkpoint["sequence"]
        s.expected,s.materials=restore_expected(checkpoint)
        return s
    def edit_state(self): return self.expected,self.materials
    def execute(self,raw):
        op=rpc.scene_validate(raw,self.seq+1)
        _,self.seq,_,i,x,y,z,_,_=rpc.REQ.unpack(raw)
        if op==4:
            self.expected[self.seq]={"kind":i,"parent":x,"position":(10000,10000,10000)}
            result=(self.seq,i,x)
        elif op==5:
            self.expected[i]["position"]=(x,y,z); result=(x,y,z)
        elif op==6: result=self.expected[i]["position"]
        elif op==9: result=(i,self.expected[i]["kind"],self.expected[i]["parent"])
        elif op==33: self.transaction=copy.deepcopy(self.expected); result=(1,0,0)
        elif op==35: self.expected=self.transaction; self.transaction=None; result=(1,0,0)
        elif op==10:
            self.closed=True; self.scene_path.write_bytes(b"fixture"); result=(len(self.expected),0,0)
        else: raise AssertionError(op)
        return rpc.RES.pack(rpc.MAGIC,self.seq,0,*result)

class SessionTests(unittest.TestCase):
    def test_interleaved_and_resumed_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            sessions=SceneSessions(tmp,None,("a"*64,"fixture","b"*64),1,capacity=2,scene_type=FixtureScene)
            a,b=sessions.open(),sessions.open()
            with self.assertRaises(ValueError): sessions.open()
            raw=rpc.scene_request(1,4,2)
            sessions.execute(a,raw)
            sessions.execute(b,rpc.scene_request(1,4,3))
            self.assertEqual(sessions.describe(a)["objects"][0]["object_id"],a+":1")
            self.assertEqual(sessions.describe(b)["objects"][0]["object_id"],b+":1")
            sessions.checkpoint(a); sessions.retire(a)
            resumed=sessions.open(a)
            self.assertNotEqual(resumed,a)
            self.assertEqual(sessions.describe(resumed)["objects"][0]["object_id"],resumed+":1")
            response=sessions.execute(resumed,rpc.scene_request(3,9,1))
            self.assertEqual(rpc.scene_response(rpc.scene_request(3,9,1),response),(0,(1,2,0)))
            self.assertEqual(sessions.describe(b)["sequence"],1)

    def test_checkpoint_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Checkpoints(tmp,("a"*64,"fixture","b"*64))
            key="1"*32
            path,*_=store.paths(key)
            path.write_bytes(b"managed scene")
            scene=SimpleNamespace(closed=True,transaction=None,seq=8,
                expected={1:{"position":(1,2,3),"keys":{2:7}}},materials={3:(1,2,3)},
                edit_state=lambda:({1:{"position":(1,2,3)}},{}))
            store.publish(key,scene)
            data=store.load(key)
            self.assertEqual(restore_expected(data),(scene.expected,scene.materials))
            with self.assertRaises(ValueError): store.publish(key,scene)
            with self.assertRaises(ValueError): store.load("../scene")
            with self.assertRaises(ValueError): Checkpoints(tmp,("c"*64,"fixture","b"*64)).load(key)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError): store.load(key)
if __name__=="__main__": unittest.main()
