import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from dataclasses import replace
from binding_codegen.native_batch import plan,compile_plan
from binding_codegen.native_link import stage,inspect_exports
from capability_registry.native_admission import compile_admission,SCOPE
from capability_registry.linker import Context,Linker
from capability_registry.dispatcher import Dispatcher

class NativeAdmissionTests(unittest.TestCase):
    def test_reviewed_linked_signature_routes_and_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Int32 GetValue(Int32 i) const; Bool IsReady() const; };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary="b"*64
            rows,_=plan(archive)
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,
                "selected":len(rows),"counts":{"object_compiled":len(rows)},"linked":False,"runtime_enabled":False},"results":results}
            source=root/"main.cpp";source.write_text("// disposable")
            staged=stage(archive,objects,source)
            exports="\n".join(f" {i+1} 0 00001000 {row['symbol']}" for i,row in enumerate(staged["exports"]))
            linked=inspect_exports(staged,exports,binary)
            row=next(r for r in rows if "::GetValue(" in r["signature"]);ident=row["id"]
            review={"id":ident,"signature":row["signature"],"review_id":"fixture-review","argument_bounds":[[0,10]],"result_bounds":[0,100]}
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"fixture","reviews":[review]}
            namespace="a"*32;receiver=namespace+":1"
            class Backend:
                calls=0
                def validate(self,kind,resource,signature,args):
                    return kind=="BaseObject" and resource==receiver and signature==ident and args[0]<5
                def read(self,signature,resource,args):
                    self.calls+=1
                    return [args[0]+1]
            backend=Backend();mismatch=False
            def observe(signature,resource,args):return [99 if mismatch else args[0]+1]
            def compile_review(data=manifest,evidence=linked,identity=(sdk,"fixture",binary)):
                return compile_admission(archive,objects,evidence,data,identity,namespace=namespace,backend=backend,observer=observe)
            inv,routes,handlers=compile_review()
            self.assertEqual(inv["capabilities"][0]["id"],ident)
            self.assertTrue(routes[0].acceptance_only)
            self.assertFalse(routes[0].enabled)
            self.assertEqual(compile_review({**manifest,"reviews":[]})[1],[])
            with self.assertRaises(ValueError):compile_review({**manifest,"reviews":[review,review]})
            with self.assertRaises(ValueError):compile_review({**manifest,"binary_sha256":"c"*64})
            with self.assertRaises(ValueError):compile_review(evidence=inspect_exports(staged,"",binary))
            unsupported=next(r for r in rows if "::IsReady(" in r["signature"])
            with self.assertRaises(ValueError):compile_review({**manifest,"reviews":[{**review,"id":unsupported["id"],"signature":unsupported["signature"]}]})
            context=Context(sdk,"fixture",binary,"session",SCOPE,frozenset({"capability:"+ident,"effect:read"}),True)
            self.assertEqual(Linker(inv,routes).resolve(ident,context).status,"no_verified_route")
            dispatcher=Dispatcher(Linker(inv,routes,acceptance_mode=True),handlers)
            dispatcher.open_session("session",lambda:context)
            counter=0
            def call(value,resource=receiver):
                nonlocal counter
                counter+=1
                f=dispatcher.submit("session",json.dumps({"id":str(counter),"capability":ident,"effect":"read",
                    "arguments":{"receiver_id":resource,"arguments":[value]}}).encode())
                dispatcher.pump()
                return f.result()
            for value,resource in [(True,receiver),(11,receiver),(5,receiver),(1,"c"*32+":1")]:
                self.assertEqual(call(value,resource)["status"],"invalid_arguments")
            self.assertEqual(backend.calls,0)
            self.assertEqual(call(2)["result"],{"value":[3]})
            context=replace(context,permissions=frozenset())
            self.assertEqual(call(2)["status"],"no_verified_route")
            context=replace(context,permissions=frozenset({"capability:"+ident,"effect:read"}))
            mismatch=True
            self.assertEqual(call(2)["status"],"state_uncertain")
            self.assertEqual(call(2)["status"],"session_quarantined")
            self.assertEqual(backend.calls,2)

    def test_installed_setter_requires_linked_readback_and_write_permission(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Vector GetReviewedVector() const; void SetReviewedVector(const Vector& v); };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest();binary="b"*64
            rows,_=plan(archive)
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,
                "selected":2,"counts":{"object_compiled":2},"linked":False,"runtime_enabled":False},"results":results}
            writer=next(r for r in rows if "::SetReviewedVector(" in r["signature"])
            getter=next(r for r in rows if "::GetReviewedVector(" in r["signature"])
            ident=writer["id"]
            review={"id":ident,"signature":writer["signature"],"review_id":"local-setter-review",
                "argument_bounds":[[-10,10]],"result_bounds":[-20,20],"readback_id":getter["id"]}
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,objects,source,{"schema_version":1,"archive_sha256":sdk,"reviews":[{**review,"guard":"value_write"}]})
            exports="\n".join(f" {i+1} 0 00001000 {row['symbol']}" for i,row in enumerate(staged["exports"]))
            exports+="\n 99 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            linked=inspect_exports(staged,exports,binary)
            namespace="a"*32;receiver=namespace+":1"
            class Backend:
                state=[0,0,0];calls=0
                def validate(self,kind,resource,signature,args):return kind=="BaseObject" and resource==receiver
                def read(self,*args):raise AssertionError("setter cannot use read")
                def write(self,signature,resource,args):
                    self.calls+=1;self.state=list(args[0]);return self.state
            backend=Backend();mismatch=False
            def observe(signature,resource,args):
                self.assertEqual((signature,resource,args),(getter["id"],receiver,()))
                return [0,0,0] if mismatch else backend.state
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary,"host_build":"fixture","reviews":[review]}
            def admit(evidence=linked,data=manifest):
                return compile_admission(archive,objects,evidence,data,(sdk,"fixture",binary),
                    namespace=namespace,backend=backend,observer=observe)
            inventory,routes,handlers=admit()
            self.assertEqual(routes[0].effect,"write")
            with self.assertRaises(ValueError):admit({**linked,"owner_policy_verified":False})
            with self.assertRaises(ValueError):admit(data={**manifest,"reviews":[{**review,"argument_bounds":[[-9,9]]}]})
            context=Context(sdk,"fixture",binary,"session",SCOPE,frozenset({"capability:"+ident,"effect:read"}),True)
            dispatcher=Dispatcher(Linker(inventory,routes,acceptance_mode=True),handlers)
            dispatcher.open_session("session",lambda:context)
            counter=0
            def call(value):
                nonlocal counter
                counter+=1
                f=dispatcher.submit("session",json.dumps({"id":str(counter),"capability":ident,"effect":"write",
                    "arguments":{"receiver_id":receiver,"arguments":[value]}}).encode())
                dispatcher.pump()
                return f.result()
            self.assertEqual(call([1,2,3])["status"],"no_verified_route")
            context=replace(context,permissions=frozenset({"capability:"+ident,"effect:write"}))
            self.assertEqual(call([11,2,3])["status"],"invalid_arguments")
            self.assertEqual(backend.calls,0)
            self.assertEqual(call([1,2,3])["result"],{"value":[1,2,3]})
            mismatch=True
            self.assertEqual(call([2,3,4])["status"],"state_uncertain")
            self.assertEqual(call([3,4,5])["status"],"session_quarantined")
