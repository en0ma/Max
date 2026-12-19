"""Transport fixtures exercise no Cinema 4D Python SDK or licensed host."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from host.cinema4d import native_mcp,rpc_lab as rpc
from host.cinema4d.native_wire import managed_request

class Process:
    def poll(self):return None

class NativeMcpTests(unittest.TestCase):
    def test_native_worker_transport_uses_existing_signatures_and_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            (directory/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027000 0").encode())
            self.assertEqual(worker.ready(),"2027000")
            # A native create reply is synthetic, not real SDK evidence.
            raw=rpc.scene_request(1,4,2,0,0,0,0)
            reply=rpc.RES.pack(rpc.MAGIC,1,0,1,2,0)
            (directory/"1.response").write_bytes(reply)
            self.assertEqual(worker.execute(raw),reply)
            self.assertEqual((directory/"1.request").read_bytes(),managed_request(raw,rpc.__dict__))
            with self.assertRaises(TimeoutError):worker.execute(rpc.scene_request(2,4,2,0,0,0,0))
            self.assertTrue(worker.failed)
            with self.assertRaises(RuntimeError):worker.execute(rpc.scene_request(3,4,2,0,0,0,0))
            self.assertFalse((directory/"3.request").exists())

    def test_native_catalog_retains_existing_managed_contracts(self):
        from capability_registry.scene_catalog import lab_catalog
        self.assertEqual(native_mcp.enabled_opcodes(None),{r["opcode"] for r in lab_catalog()})

    def test_native_save_requires_artifact_before_accepting_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"b"*32);directory.mkdir()
            raw=rpc.scene_request(1,10)
            reply=rpc.RES.pack(rpc.MAGIC,1,0,0,0,0)
            (directory/"1.response").write_bytes(reply)
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            with self.assertRaises(RuntimeError):worker.execute(raw)
            self.assertTrue(worker.failed)
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"b"*32);directory.mkdir()
            (directory/"1.response").write_bytes(reply)
            (directory/"scene.c4d").write_bytes(b"synthetic scene receipt fixture")
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            self.assertEqual(worker.execute(raw),reply)
            self.assertEqual(worker.scene["path"],str(directory/"scene.c4d"))
            self.assertEqual(len(worker.scene["sha256"]),64)

    def test_resume_checkpoint_is_bound_to_native_snapshot_build_and_sequence(self):
        from host.cinema4d.native_checkpoints import publish,load,stage
        import struct
        identity=("a"*64,"2027000","b"*64)
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"saved";source.mkdir()
            (source/"scene.c4d").write_bytes(b"native fixture")
            (source/"scene.state").write_bytes(b"OBS1"+struct.pack("<d",1))
            data=publish(source,identity,"a"*32,9)
            self.assertEqual(load(source,identity[0],identity[2]),data)
            target=Path(tmp)/("omni-"+"c"*32);target.mkdir()
            stage(source,target,data)
            self.assertEqual((target/"resume.sequence").read_bytes(),struct.pack("<I",9))
            worker=native_mcp.NativeProcess(target,Process(),checkpoint=data)
            (target/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027000 9").encode())
            self.assertEqual(worker.ready(),identity[1])
            self.assertEqual(worker.namespace,"a"*32)
            self.assertEqual(worker.sequence,9)
            raw=rpc.scene_request(10,4,2)
            reply=rpc.RES.pack(rpc.MAGIC,10,0,10,2,0)
            (target/"10.response").write_bytes(reply)
            self.assertEqual(worker.execute(raw),reply)
            with self.assertRaises(ValueError):load(source,identity[0],"d"*64)
            (source/"scene.state").write_bytes(b"OBS1"+struct.pack("<d",2))
            with self.assertRaises(ValueError):load(source,identity[0],identity[2])


    def test_native_generated_discovery_manifest_and_receipt(self):
        import hashlib
        import zipfile
        from binding_codegen.native_batch import plan,compile_plan
        from binding_codegen.native_link import stage,inspect_exports
        from host.cinema4d.native_discovery_session import NativeDiscoverySession
        from host.cinema4d.native_wire import RESULT_HEADER
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct BaseObject { Float GetReviewed() const; void SetReviewed(Float value); };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary="b"*64
            rows,_=plan(archive)
            getter=next(r for r in rows if "::GetReviewed(" in r["signature"])
            setter=next(r for r in rows if "::SetReviewed(" in r["signature"])
            read={"id":getter["id"],"signature":getter["signature"],"review_id":"fixture-read","argument_bounds":[],"result_bounds":[-10,10]}
            write={"id":setter["id"],"signature":setter["signature"],"review_id":"fixture-write","argument_bounds":[[-10,10]],"result_bounds":[-10,10],"readback_id":getter["id"]}
            receipts,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,"selected":2,"counts":{"object_compiled":2},"linked":False,"runtime_enabled":False},"results":receipts}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,{"schema_version":1,"archive_sha256":sdk,"reviews":[{**read,"guard":"none"},{**write,"guard":"value_write"}]})
            exports="\n".join(f" {i+1} 0 00001000 {r['symbol']}" for i,r in enumerate(staged["exports"]))
            exports+="\n 99 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            links=inspect_exports(staged,exports,binary)
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"2027000","reviews":[read,write]}
            directory=root/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            worker.identity=(sdk,"2027000",binary)
            (directory/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027000 0 D"+staged["owner_policy_sha256"]).encode())
            self.assertEqual(worker.ready(),"2027000")
            session=NativeDiscoverySession(worker,archive,objects,links,manifest)
            self.assertEqual(set(session.rows),{getter["id"],setter["id"]})
            self.assertTrue(session.rows[setter["id"]]["checkpoint_observed"])
            receiver=worker.namespace+":1"
            with self.assertRaises(ValueError):session.prepare(setter["id"],{"receiver_id":receiver,"arguments":[True]})
            with self.assertRaises(ValueError):session.prepare(getter["id"],{"receiver_id":"c"*32+":1","arguments":[]})
            (directory/"1.response").write_bytes(RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(setter["id"][3:]),1,0,2)+struct.pack("<d",4.0))
            self.assertEqual(session.invoke(setter["id"],{"receiver_id":receiver,"arguments":[4]}),{"status":"verified","result":{"value":[4.0]}})
            self.assertEqual(session.seq,1)
            with self.assertRaises(ValueError):NativeDiscoverySession(worker,archive,objects,links,{**manifest,"reviews":[{**read,"result_bounds":[-9,9]}]})
            worker.discovery_marker="0"*64
            with self.assertRaises(ValueError):NativeDiscoverySession(worker,archive,objects,links,manifest)


    def test_reviewed_exact_wide_values_and_multi_argument_guards(self):
        import hashlib
        import zipfile
        from binding_codegen.native_batch import plan,compile_plan
        from binding_codegen.native_link import stage,inspect_exports
        from host.cinema4d.native_discovery_session import NativeDiscoverySession
        from host.cinema4d.native_wire import RESULT_HEADER
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct BaseObject { Int64 GetReviewed(Int64 value, Bool gate) const; };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary="b"*64
            rows,_=plan(archive);row=rows[0];ident=row["id"]
            limit=["-9223372036854775808","9223372036854775807"]
            review={"id":ident,"signature":row["signature"],"review_id":"fixture","argument_bounds":[limit,[False,True]],"result_bounds":limit}
            receipts,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,"selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},"results":receipts}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,{"schema_version":1,"archive_sha256":sdk,"reviews":[{**review,"guard":"bounded_values"}]})
            exports=" 1 0 00001000 "+staged["exports"][0]["symbol"]+"\n 2 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            links=inspect_exports(staged,exports,binary)
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"2027000","reviews":[review]}
            directory=root/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            worker.identity=(sdk,"2027000",binary);worker.discovery_marker=staged["owner_policy_sha256"]
            session=NativeDiscoverySession(worker,archive,objects,links,manifest)
            receiver=worker.namespace+":1"
            for value in (2**53,"9223372036854775808","-0"):
                with self.assertRaises(ValueError):session.prepare(ident,{"receiver_id":receiver,"arguments":[value,True]})
            (directory/"1.response").write_bytes(RESULT_HEADER.pack(b"OR03",1,bytes.fromhex(ident[3:]),1,0,9)+struct.pack("<q",2**63-1))
            self.assertEqual(session.invoke(ident,{"receiver_id":receiver,"arguments":[limit[0],True]})["result"]["value"],[limit[1]])
            self.assertEqual((directory/"1.request").read_bytes()[32:],struct.pack("<BqBB",9,-(2**63),5,1))

    def test_generated_borrowed_object_receipt_is_scoped(self):
        import hashlib
        import zipfile
        from binding_codegen.native_batch import plan,compile_plan
        from binding_codegen.native_link import stage,inspect_exports
        from host.cinema4d.native_discovery_session import NativeDiscoverySession
        from host.cinema4d.native_wire import RESULT_HEADER
        from host.cinema4d.discovery_mcp import schemas
        from capability_registry.scene_catalog import SCENE_LIMIT
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct BaseObject { const BaseObject* GetRelated() const; };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary="b"*64
            rows,_=plan(archive);row=rows[0];ident=row["id"]
            review={"id":ident,"signature":row["signature"],"review_id":"fixture","argument_bounds":[],"result_bounds":[0,SCENE_LIMIT]}
            receipts,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,"selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},"results":receipts}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,{"schema_version":1,"archive_sha256":sdk,"reviews":[{**review,"guard":"none"}]})
            exports=" 1 0 00001000 "+staged["exports"][0]["symbol"]+"\n 2 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            links=inspect_exports(staged,exports,binary)
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"2027000","reviews":[review]}
            directory=root/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            worker.identity=(sdk,"2027000",binary);worker.discovery_marker=staged["owner_policy_sha256"]
            worker.sequence=2
            session=NativeDiscoverySession(worker,archive,objects,links,manifest)
            receiver=worker.namespace+":1"
            args={"receiver_id":receiver,"arguments":[]}
            self.assertIn("oneOf",schemas(session.rows[ident])[1]["properties"]["value"]["items"])
            for seq,result,expected in ((3,2,worker.namespace+":2"),(4,0,None)):
                (directory/(str(seq)+".response")).write_bytes(RESULT_HEADER.pack(b"OR03",seq,bytes.fromhex(ident[3:]),1,0,6)+struct.pack("<I",result))
                self.assertEqual(session.invoke(ident,args)["result"]["value"],[expected])
            (directory/"5.response").write_bytes(RESULT_HEADER.pack(b"OR03",5,bytes.fromhex(ident[3:]),1,0,6)+struct.pack("<I",100))
            with self.assertRaises(RuntimeError):session.invoke(ident,args)
            self.assertTrue(worker.failed)

    def test_combined_discovery_preserves_owner_and_checkpoint_guard(self):
        from types import SimpleNamespace
        from host.cinema4d.combined_discovery import CombinedDiscovery
        from host.cinema4d.native_discovery_session import NativeDiscoverySession
        worker=SimpleNamespace(namespace="a"*32,sequence=1)
        class Provider:
            def __init__(self,name):
                self.worker=worker;self.namespace=worker.namespace
                self.rows={name:{"id":name}};self.discovery_writes_uncheckpointed=False
            def reserve(self,count):
                if not 1<=count<=8:raise ValueError("budget")
            def prepare(self,ident,args):return ident,args
            def invoke(self,ident,args):
                self.worker.sequence+=1;return {"status":"verified","result":args}
        a=Provider("a");b=Provider("b");combined=CombinedDiscovery(a,b)
        self.assertEqual(set(combined.rows),{"a","b"})
        self.assertEqual(combined.invoke("b",{"value":3})["result"],{"value":3})
        self.assertEqual(combined.seq,2)
        a.discovery_writes_uncheckpointed=True
        self.assertTrue(combined.discovery_writes_uncheckpointed)
        with self.assertRaises(ValueError):CombinedDiscovery(a,Provider("a"))
        foreign=Provider("c");foreign.worker=SimpleNamespace(namespace=worker.namespace)
        with self.assertRaises(ValueError):CombinedDiscovery(a,foreign)
        native=NativeDiscoverySession.__new__(NativeDiscoverySession);native.namespace=worker.namespace
        self.assertEqual(native.receiver({"receiver":"BaseMaterial"},worker.namespace+":m2"),2)
        with self.assertRaises(ValueError):native.receiver({"receiver":"BaseObject"},worker.namespace+":m2")

    def test_external_generated_read_scope_and_marker(self):
        from host.cinema4d.native_discovery_session import NativeDiscoverySession
        from host.cinema4d.discovery_mcp import schemas
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/("omni-"+"a"*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01,external=True)
            marker="c"*64
            (directory/"ready").write_bytes(("OBN1 "+worker.nonce+" 2027000 0 G1 D"+marker).encode())
            self.assertEqual(worker.ready(),"2027000")
            self.assertEqual(worker.discovery_marker,marker)
            self.assertTrue(worker.graph_available)
            session=NativeDiscoverySession.__new__(NativeDiscoverySession)
            session.external=True;session.namespace=worker.namespace
            self.assertEqual(session.receiver({"receiver":"BaseMaterial"},worker.namespace+":e9000"),9000)
            with self.assertRaises(ValueError):session.receiver({"receiver":"BaseObject"},worker.namespace+":1")
            row={"receiver":"BaseMaterial","target":"BaseMaterial","document_scope":"external","arguments":[],
                "argument_bounds":[],"result_type":"managed_resource","result_bounds":[0,1024],"components":1}
            inputs,outputs=schemas(row)
            self.assertIn(":e",inputs["properties"]["receiver_id"]["pattern"])
            self.assertIn(":e",outputs["properties"]["value"]["items"]["oneOf"][1]["pattern"])


    def test_runtime_inventory_is_correlated_and_never_an_execution_route(self):
        from host.cinema4d.runtime_inventory import parse
        from host.cinema4d.native_jobs import LocalTools
        from host.cinema4d.scene_mcp import register
        from types import SimpleNamespace
        from threading import RLock
        ns="a"*32
        raw=(f"OBI1 {ns} 2027000\nC 123 537562646976696465 -\n"
             "P 3 1 0 0 1\nR 5 1 1 1 1 1 1 0\nI 1\nM -1 0 0\nEND\n").encode()
        inventory=parse(raw,ns,"2027000")
        self.assertEqual(inventory["summary"]["public_reflection_probe"],"unavailable")
        key="observed:classic-command:123"
        self.assertFalse(inventory["rows"][key]["invocable"])
        for malformed in (raw.replace(b"P 3 1",b"P 3 2"),raw.replace(b"R 5",b"R 6"),
                          raw.replace(b"C 123",b"C -123"),raw.replace(b"END",b"BAD")):
            with self.assertRaises(ValueError):parse(malformed,ns,"2027000")
        with self.assertRaises(ValueError):parse(raw,"b"*32,"2027000")
        tools=LocalTools()
        session=SimpleNamespace(lock=RLock())
        register(tools,session,namespace=ns,enabled_opcodes=[],runtime_inventory=inventory)
        self.assertEqual(len(tools.functions),4)
        search=tools.functions["search_capabilities"]
        self.assertEqual(search("Subdivide").capabilities,[])
        self.assertEqual(search("Subdivide",True).capabilities[0]["id"],key)
        description=tools.functions["describe_capability"](key)
        self.assertEqual(description.input_schema,{"not":{}})
        with self.assertRaises(ValueError):tools.functions["invoke_capability"](key,{})

    def test_modern_command_observation_requires_native_declared_match_counts(self):
        from host.cinema4d.runtime_inventory import parse
        ns="a"*32
        ident="net.maxon.command.fixture"
        raw=(f"OBI1 {ns} 2027000\nP 0 0 0 0 1\nR 0 1 0 0 0 0 0 0\nI 1\n"
             f"D {'FIXTURE'.encode().hex()} {ident.encode().hex()}\nM 2 1 1\nEND\n").encode()
        inventory=parse(raw,ns,"2027000")
        row=next(iter(inventory["rows"].values()))
        self.assertEqual(row["public_registry_id"],ident)
        self.assertFalse(row["invocable"])
        self.assertEqual(inventory["summary"]["modern_declared_matches"],1)
        with self.assertRaises(ValueError):parse(raw.replace(b"M 2 1 1",b"M 2 1 0"),ns,"2027000")
