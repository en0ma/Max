import socket
import tempfile
import threading
import time
import unittest
from host.cinema4d.sessions import SceneSessions
from host.cinema4d.session_broker import SessionBroker,verify_network_sessions
from host.cinema4d import rpc_lab as rpc
from tests.cinema4d.test_sessions import FixtureScene

class BrokerTests(unittest.TestCase):
    def test_full_network_conformance(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager=SceneSessions(tmp,None,("a"*64,"fixture","b"*64),1,scene_type=FixtureScene)
            self.assertEqual(verify_network_sessions(manager),
                {"verified":True,"clients":2,"credential_replay_rejected":True})
            self.assertFalse(manager.sessions)

    def test_two_clients_and_one_use_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager=SceneSessions(tmp,None,("a"*64,"fixture","b"*64),1,scene_type=FixtureScene)
            a,b=manager.open(),manager.open()
            with SessionBroker(manager,timeout=3) as broker:
                ga,gb=broker.issue(a),broker.issue(b)
                with self.assertRaises(ValueError): broker.issue(a)
                with socket.create_connection(("127.0.0.1",broker.port),timeout=2) as bad:
                    bad.sendall(b"x"*32)
                    self.assertEqual(rpc.recv_exact(bad,1),b"\0")
                results={}; errors=[]
                def worker(grant,kind):
                    try:
                        with socket.create_connection(("127.0.0.1",grant["port"]),timeout=3) as s:
                            s.sendall(bytes.fromhex(grant["token"]))
                            if rpc.recv_exact(s,1)!=b"\1": raise RuntimeError("auth")
                            raw=rpc.scene_request(1,4,kind)
                            s.sendall(raw)
                            results[kind]=rpc.scene_response(raw,rpc.recv_exact(s,rpc.RES.size))
                    except Exception as exc: errors.append(exc)
                threads=[threading.Thread(target=worker,args=(ga,2)),threading.Thread(target=worker,args=(gb,3))]
                for t in threads:t.start()
                deadline=time.monotonic()+4
                while any(t.is_alive() for t in threads) and time.monotonic()<deadline:
                    broker.pump(); time.sleep(.005)
                for t in threads:t.join(1)
                self.assertFalse(errors)
                self.assertEqual(results,{2:(0,(1,2,0)),3:(0,(1,3,0))})
                with socket.create_connection(("127.0.0.1",broker.port),timeout=2) as replay:
                    replay.sendall(bytes.fromhex(ga["token"]))
                    self.assertEqual(rpc.recv_exact(replay,1),b"\0")
                self.assertEqual(manager.describe(a)["objects"][0]["kind"],2)
                self.assertEqual(manager.describe(b)["objects"][0]["kind"],3)
                with self.assertRaises(ValueError):manager.execute(a,rpc.scene_request(2,9,1))
if __name__=="__main__":unittest.main()
