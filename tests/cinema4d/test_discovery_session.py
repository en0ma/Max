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
