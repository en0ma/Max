import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d.sessions import Checkpoints,restore_expected

class SessionTests(unittest.TestCase):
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
