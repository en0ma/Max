import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
from binding_codegen.native_batch import plan,compile_plan
from binding_codegen.native_link import stage,inspect_exports
from host.cinema4d.discovery_session import DiscoverySession
from host.cinema4d.native_wire import HEADER,RESULT_HEADER

class DiscoverySessionTests(unittest.TestCase):
    def test_binary_bound_host_session_and_shared_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip";plugin=root/"fixture.xdl64"
            plugin.write_bytes(b"fixture binary")
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct PointObject { Vector GetReviewedPoint(Int32 i) const; };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary=hashlib.sha256(plugin.read_bytes()).hexdigest()
            rows,_=plan(archive);row=rows[0];ident=row["id"]
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},"results":results}
            review={"id":ident,"signature":row["signature"],"review_id":"fixture","argument_bounds":[[0,8]],"result_bounds":[-10,10]}
            pre={"schema_version":1,"archive_sha256":sdk,"reviews":[{**review,"guard":"point_index"}]}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,pre)
            exports=" 1 0 00001000 "+staged["exports"][0]["symbol"]+"\n 2 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            linked=inspect_exports(staged,exports,binary)
            manifest={"schema_version":1,"archive_sha256":sdk,"host_build":"fixture","binary_sha256":binary,"reviews":[review]}
            class Scene:
                nonce="a"*32;seq=9;closed=False;transaction=None;expected={7:{"kind":7}}
                def find_object(self,i):return self if i==7 else None
                def GetPointCount(self):return 4
                def _exchange_discovery(self,raw):
                    _,seq,sig,receiver,count=HEADER.unpack_from(raw)
                    if seq!=self.seq+1:raise RuntimeError("sequence")
                    self.seq=seq
                    return RESULT_HEADER.pack(b"OR03",seq,sig,receiver,0,3)+struct.pack("<3d",1,2,3)
            scene=Scene();mismatch=False
            def observer(*args):return [1,2,4] if mismatch else [1,2,3]
            def create(review_manifest=manifest,evidence=linked):
                return DiscoverySession(scene,archive,objects,evidence,review_manifest,(sdk,"fixture",binary),
                    plugin_file=plugin,observer=observer,permissions={"effect:read","capability:"+ident})
            with self.assertRaises(ValueError):create({**manifest,"reviews":[{**review,"result_bounds":[-9,9]}]})
            with self.assertRaises(ValueError):create(evidence={**linked,"owner_policy_verified":False})
            session=create();resource=scene.nonce+":7"
            from host.cinema4d.discovery_mcp import register
            class Server:
                def __init__(self):self.tools={}
                def tool(self):
                    def decorate(fn):self.tools[fn.__name__]=fn;return fn
                    return decorate
            server=Server();register(server,session)
            self.assertEqual(set(server.tools),{"search_capabilities","describe_capability","invoke_capability","invoke_batch"})
            self.assertEqual(server.tools["search_capabilities"]("GetReviewedPoint")["capabilities"][0]["id"],ident)
            self.assertEqual(server.tools["describe_capability"](ident)["input_schema"]["properties"]["arguments"]["prefixItems"][0]["maximum"],8)
            call=lambda value:{"capability_id":ident,"arguments":{"receiver_id":resource,"arguments":[value]}}
            with self.assertRaises(ValueError):server.tools["invoke_batch"]([call(1),call(4)])
            self.assertEqual(scene.seq,9)
            self.assertTrue(server.tools["invoke_batch"]([call(1),call(2)])["completed"])
            self.assertEqual(scene.seq,11)
            self.assertEqual(session.invoke(ident,resource,[4])["status"],"invalid_arguments")
            self.assertEqual(scene.seq,11)
            self.assertEqual(session.invoke(ident,resource,[2])["result"],{"value":[1.,2.,3.]})
            self.assertEqual(scene.seq,12)
            mismatch=True
            self.assertEqual(session.invoke(ident,resource,[2])["status"],"state_uncertain")
            self.assertTrue(scene.closed)
            session.close()

            # Exclusive manager lifecycle: resume at the actual shared sequence,
            # but discard an uncertain document rather than publishing it.
            from host.cinema4d.sessions import SceneSessions
            from host.cinema4d.scene_owner import SceneOwner
            from host.cinema4d import rpc_lab as rpc
            from types import SimpleNamespace
            killed=[]
            class ManagedScene(Scene):
                def __init__(self):
                    self.seq=9;self.closed=False;self.transaction=None
                    self.doc=object()
                    self.c4d=SimpleNamespace(documents=SimpleNamespace(KillDocument=killed.append))
                def execute(self,raw):
                    self.seq+=1
                    op=rpc.scene_validate(raw,self.seq)
                    if op!=9:raise AssertionError(op)
                    return rpc.RES.pack(rpc.MAGIC,self.seq,0,7,7,0)
            manager=SceneSessions(root/"workspace",None,(sdk,"fixture",binary),1,scene_type=ManagedScene)
            scene=ManagedScene();key=scene.nonce
            manager.sessions[key]=(scene,SceneOwner(scene.execute,None,manager.identity,start_sequence=scene.seq))
            mismatch=False
            def bind(server,permissions=None):
                return manager.bind_discovery_mcp(key,server,archive,objects,linked,manifest,plugin_file=plugin,
                    observer=observer,permissions={"effect:read","capability:"+ident} if permissions is None else permissions)
            # Unauthorized signatures must not be advertised.
            denied=Server();bind(denied,{"effect:read"})
            self.assertEqual(denied.tools["search_capabilities"](),{"capabilities":[]})
            with self.assertRaises(ValueError):denied.tools["invoke_capability"](**call(1))
            manager.close_discovery_mcp(key)
            self.assertEqual(scene.seq,9)
            server=Server();bind(server)
            with self.assertRaises(ValueError):bind(Server())
            with self.assertRaises(ValueError):manager.execute(key,rpc.scene_request(10,9,7))
            self.assertEqual(server.tools["invoke_capability"](**call(1))["result"],{"value":[1.,2.,3.]})
            manager.close_discovery_mcp(key)
            self.assertNotIn(key,manager.bound)
            self.assertEqual(manager.sessions[key][1].start_sequence,10)
            with self.assertRaises(RuntimeError):server.tools["search_capabilities"]()
            raw=rpc.scene_request(11,9,7)
            self.assertEqual(rpc.scene_response(raw,manager.execute(key,raw)),(0,(7,7,0)))
            server=Server();bind(server);mismatch=True
            batch=server.tools["invoke_batch"]([call(1),call(2)])
            self.assertEqual([r["status"] for r in batch["outcomes"]],["state_uncertain","not_executed"])
            manager.close_discovery_mcp(key)
            self.assertNotIn(key,manager.sessions)
            self.assertEqual(killed,[scene.doc])

            # Combined catalog and shared native sequence across managed and
            # discovered calls, without adding tool names.
            scene=ManagedScene();mismatch=False
            manager.sessions[key]=(scene,SceneOwner(scene.execute,None,manager.identity,start_sequence=scene.seq))
            server=Server()
            combined=manager.bind_combined_mcp(key,server,archive,objects,linked,manifest,plugin_file=plugin,
                observer=observer,permissions={"effect:read","capability:"+ident})
            listed=server.tools["search_capabilities"]().capabilities
            inspect=next(r["id"] for r in listed if r.get("name")=="inspect_object")
            self.assertIn(ident,{r["id"] for r in listed})
            from host.cinema4d.scene_mcp import BatchItem
            managed={"capability_id":inspect,"arguments":{"object_id":resource}}
            batch=server.tools["invoke_batch"]([BatchItem(**managed),BatchItem(**call(1)),BatchItem(**managed)])
            self.assertTrue(batch.structuredContent["completed"],batch.structuredContent)
            self.assertEqual(scene.seq,12)
            self.assertEqual(combined.backend.sequence,12)
            self.assertEqual(manager.sessions[key][1].start_sequence,11)
            with self.assertRaises(ValueError):
                server.tools["invoke_batch"]([BatchItem(**managed),BatchItem(**call(4))])
            self.assertEqual(scene.seq,12)
            combined.close()

