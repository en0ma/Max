import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from binding_codegen.discovery_owner import policy_digest
from host.cinema4d.discovery_persistence import PersistencePolicy
from host.cinema4d.sessions import Checkpoints

class DiscoveryPersistenceTests(unittest.TestCase):
    def test_reopened_document_and_binary_bound_policy(self):
        sdk="a"*64;binary="b"*64;identity=(sdk,"fixture",binary)
        writer="ob:"+"1"*32;getter="ob:"+"2"*32
        row={"id":writer,"readback_id":getter,"guard":"value_write","components":3,
             "result_type":"double","result_bounds":[-10,10]}
        evidence={"owner_reviews":[row],"owner_policy_verified":True,
                  "owner_policy_sha256":policy_digest(sdk,[row]),
                  "report":{"archive_sha256":sdk,"binary_sha256":binary},
                  "results":[{"id":i,"status":"linked_export"} for i in (writer,getter)]}
        def observe(doc,method,receiver):
            self.assertEqual(method,getter)
            return doc[receiver]
        policy=PersistencePolicy(identity,evidence,observe,"fixture-v1")
        journal=policy.journal();live={1:[1,2,3]}
        journal.record(live,writer,1,[1,2,3])
        reopened={1:[1,2,3]}
        journal.verify(reopened)
        with self.assertRaises(RuntimeError):journal.verify({1:[0,2,3]})
        with self.assertRaises(RuntimeError):journal.record(live,writer,1,[4,5,6])
        self.assertEqual(journal.snapshot()["entries"][0]["value"],[1,2,3])
        with tempfile.TemporaryDirectory() as tmp:
            store=Checkpoints(tmp,identity);key="c"*32;path,*_=store.paths(key)
            path.write_bytes(b"fixture")
            scene=SimpleNamespace(closed=True,transaction=None,seq=8,expected={1:{"position":[0,0,0]}},
                materials={},edit_state=lambda:{},doc=live,discovery_journal=journal)
            with self.assertRaises(ValueError):store.publish(key,scene)
            scene.discovery_save_verified=True
            store.publish(key,scene)
            data=store.load(key)
            restored=policy.journal(data["discovery"]);restored.verify(reopened)
            with self.assertRaises(RuntimeError):restored.verify({1:[1,2,0]})
            other=PersistencePolicy(identity,evidence,observe,"fixture-v2")
            with self.assertRaises(ValueError):other.journal(data["discovery"])

    def test_admitted_setter_records_document_relative_readback(self):
        import hashlib
        import struct
        import zipfile
        from binding_codegen.native_batch import plan,compile_plan
        from binding_codegen.native_link import stage,inspect_exports
        from host.cinema4d.discovery_session import DiscoverySession
        from host.cinema4d.native_wire import HEADER,RESULT_HEADER
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip";plugin=root/"fixture.xdl64"
            plugin.write_bytes(b"fixture binary")
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Vector GetReviewedVector() const; void SetReviewedVector(const Vector& v); };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary=hashlib.sha256(plugin.read_bytes()).hexdigest()
            identity=(sdk,"fixture",binary)
            rows,_=plan(archive);writer=next(r for r in rows if "::SetReviewedVector(" in r["signature"])
            getter=next(r for r in rows if "::GetReviewedVector(" in r["signature"])
            ident=writer["id"]
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,
                "selected":2,"counts":{"object_compiled":2},"linked":False,"runtime_enabled":False},"results":results}
            review={"id":ident,"signature":writer["signature"],"review_id":"local-setter-review",
                "argument_bounds":[[-10,10]],"result_bounds":[-20,20],"readback_id":getter["id"]}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,{"schema_version":1,"archive_sha256":sdk,"reviews":[{**review,"guard":"value_write"}]})
            exports="\n".join(f" {i+1} 0 00001000 {row['symbol']}" for i,row in enumerate(staged["exports"]))
            exports+="\n 99 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            linked=inspect_exports(staged,exports,binary)
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"fixture","reviews":[review]}
            class Scene:
                nonce="a"*32;seq=9;closed=False;transaction=None;expected={7:{"kind":7}}
                def __init__(self):self.doc={7:[0.,0.,0.]}
                def find_object(self,i):return self if i==7 else None
                def GetDown(self):return None
                def GetTags(self):return []
                def GetCTracks(self):return []
                def _exchange_discovery(self,raw):
                    _,seq,sig,receiver,count=HEADER.unpack_from(raw)
                    if seq!=self.seq+1 or count!=1:raise RuntimeError("sequence")
                    self.seq=seq
                    tag,*values=struct.unpack_from("<B3d",raw,32)
                    if tag!=3:raise RuntimeError("codec")
                    self.doc[receiver]=values
                    return RESULT_HEADER.pack(b"OR03",seq,sig,receiver,0,3)+struct.pack("<3d",*values)
            scene=Scene();resource=scene.nonce+":7"
            def document_observer(doc,method,receiver):
                self.assertEqual(method,getter["id"])
                return doc[receiver]
            def observer(method,resource,args):
                self.assertEqual(args,())
                return document_observer(scene.doc,method,int(resource.split(":")[1]))
            policy=PersistencePolicy(identity,linked,document_observer,"fixture-v1")
            session=DiscoverySession(scene,archive,objects,linked,manifest,identity,plugin_file=plugin,
                observer=observer,permissions={"effect:write","capability:"+ident},discovery_persistence=policy)
            result=session.invoke(ident,resource,[[1,2,3]])
            self.assertEqual(result["status"],"verified")
            self.assertFalse(getattr(scene,"discovery_writes_uncheckpointed",False))
            journal=scene.discovery_journal
            self.assertEqual(journal.snapshot()["entries"],[{"setter":ident,"receiver":7,"value":[1.,2.,3.]}])
            journal.verify({7:[1,2,3]})
            with self.assertRaises(RuntimeError):journal.verify({7:[1,2,0]})
            self.assertEqual(session.invoke(ident,resource,[[3,4,5]])["status"],"verified")
            self.assertEqual(journal.snapshot()["entries"][0]["value"],[3.,4.,5.])
            session.close()
