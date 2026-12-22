import tempfile
import unittest
import zipfile
from pathlib import Path
from binding_codegen.native_batch import plan,render_batch,compile_plan

class NativeBatchTests(unittest.TestCase):
    def test_batch_and_bisection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct Extra { Int32 GetCount() const; Float GetValue(Int32 index) const; void SetValue(Float v); Vector GetVector() const; };")
            rows,_=plan(path)
            self.assertEqual(len(rows),4)
            self.assertEqual(rows,plan(path)[0])
            code=render_batch(rows)
            self.assertEqual(code.count('#include "c4d.h"'),1)
            self.assertEqual(code.count('extern "C" int ob_batch_'),4)
            bad=next(r for r in rows if "::SetValue(" in r["signature"])
            marker="ob_batch_"+bad["id"].split(":")[1]
            def compiler(code,attempt):return marker not in code,"signature_mismatch"
            results,attempts=compile_plan(rows,compiler,batch_size=4)
            self.assertGreater(attempts,1)
            self.assertEqual(sum(r["status"]=="object_compiled" for r in results),3)
            self.assertEqual(next(r for r in results if r["id"]==bad["id"])["status"],"signature_mismatch")
            results,attempts=compile_plan(rows,compiler,batch_size=4,max_attempts=1)
            self.assertEqual(attempts,1)
            self.assertTrue(all(r["status"]=="deferred_budget" for r in results))
            with self.assertRaises(ValueError):render_batch([rows[0],rows[0]])
            with self.assertRaises(ValueError):render_batch([{**rows[0],"signature":"wrong"}])

    def test_conditional_nonaccess_members_preserve_public_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h", """class CINEWARE_SINGLEINHERITANCE BaseObject {
public:
#if PLATFORM
void Other();
#endif
Vector GetFrozenPos() const;
void SetFrozenPos(const Vector& v);
#if PRIVATE
private:
#endif
Int32 GetUncertain() const;
public:
Int32 GetCertain() const;
};""")
            rows,_=plan(archive)
            methods={r["source"]["method"] for r in rows}
            self.assertEqual(methods,{"GetFrozenPos","SetFrozenPos","GetCertain"})

    def test_required_acceptance_signature_selection(self):
        from binding_codegen.discovery_acceptance import GETTER,SETTER,prelink
        from binding_codegen.native_batch import select_window
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Vector GetFrozenPos() const; void SetFrozenPos(const Vector& v); Int32 GetCount() const; };")
            rows,_=plan(path)
            manifest=prelink(path)
            self.assertEqual({r["signature"] for r in manifest["reviews"]},{GETTER,SETTER})
            other=next(r for r in rows if r["signature"] not in {GETTER,SETTER})
            selected=select_window(rows,[other],[GETTER,SETTER])
            self.assertEqual(selected,rows)
            self.assertEqual(select_window(rows,rows,[GETTER,SETTER]),rows)
            with self.assertRaises(ValueError):select_window(rows,[],["absent"])
            with self.assertRaises(ValueError):select_window(rows,[],[GETTER,GETTER])
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct BaseObject { Vector GetFrozenPos() const; };")
            with self.assertRaises(ValueError):prelink(path)

    def test_evidence_joins_exact_archive_without_admission(self):
        from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct Extra { Int32 GetCount() const; };")
            registry={"sdk_archive_sha256":"a"*64,"capabilities":[]}
            merge(registry,candidates(path)[0])
            results,_=compile_plan(plan(path)[0],lambda code,attempt:(True,"ok"))
            report={"evidence":"real_sdk_batch_object_compilation","archive_sha256":"a"*64,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False}
            merge_batch_evidence(registry,{"report":report,"results":results})
            self.assertEqual(registry["capabilities"][0]["best_evidence"],"object_compiled")
            self.assertFalse(registry["capabilities"][0]["runtime_enabled"])
            with self.assertRaises(ValueError):merge_batch_evidence(registry,{"report":{**report,"archive_sha256":"b"*64},"results":results})

    def test_discovery_link_staging_and_independent_exports(self):
        import hashlib
        from binding_codegen.native_link import stage,inspect_exports
        from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct Extra { Int32 GetCount() const; };")
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            results,_=compile_plan(plan(archive)[0],lambda code,attempt:(True,"ok"))
            report={"evidence":"real_sdk_batch_object_compilation","archive_sha256":sha,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False}
            evidence={"report":report,"results":results}
            source=root/"main.cpp";source.write_text("// disposable",encoding="utf-8")
            staged=stage(archive,evidence,source)
            symbol=staged["exports"][0]["symbol"]
            self.assertIn('__declspec(dllexport) int '+symbol,(root/"omni_discovery_link_probe.h").read_text())
            with self.assertRaises(ValueError):stage(archive,evidence,source)
            linked=inspect_exports(staged,"  1 0 00001000 "+symbol+"\n","b"*64)
            missing=inspect_exports(staged,"","b"*64)
            self.assertEqual(missing["report"]["verified"],0)
            registry={"sdk_archive_sha256":sha,"capabilities":[]};merge(registry,candidates(archive)[0])
            with self.assertRaises(ValueError):merge_link_evidence(registry,linked)
            merge_batch_evidence(registry,evidence)
            merge_link_evidence(registry,linked)
            self.assertEqual(registry["capabilities"][0]["best_evidence"],"linked_export")
            self.assertFalse(registry["capabilities"][0]["runtime_enabled"])

    def test_discovery_dispatch_generated_without_method_handlers(self):
        from binding_codegen.discovery_dispatch import generate
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Vector GetPosition() const; Int32 GetValue(Int32 i) const; Bool IsReady() const; void SetValue(Float v); };")
            rows,_=plan(path)
            code,supported=generate(rows)
            self.assertEqual(len(supported),3)
            self.assertEqual({r["components"] for r in supported},{1,3})
            self.assertTrue(any(r["result_type"]=="std::uint8_t" for r in supported))
            for row in supported:
                self.assertIn('{"'+row["id"]+'", &omni::native_call::Binding<',code)
                self.assertIn(row["symbol"]+"::"+row["symbol"],code)
            self.assertEqual(code,generate(list(reversed(rows)))[0])
            self.assertNotIn("SetValue",code)
            with self.assertRaises(ValueError):generate([rows[0],rows[0]])
            self.assertEqual(generate([])[1],[])

    def test_reviewed_owner_policy_is_opt_in_and_guarded(self):
        import hashlib
        from binding_codegen.native_link import stage
        from binding_codegen.discovery_owner import generate
        from binding_codegen.discovery_dispatch import generate as dispatch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct PointObject { Vector GetReviewedPoint(Int32 i) const; }; struct BaseObject { Float GetReviewedValue() const; };")
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            rows,_=plan(archive);_,bindings=dispatch(rows)
            row=next(r for r in rows if "::GetReviewedPoint(" in r["signature"])
            review={"id":row["id"],"signature":row["signature"],"review_id":"local-review",
                "argument_bounds":[[0,15]],"result_bounds":[-100,100],"guard":"point_index"}
            manifest={"schema_version":1,"archive_sha256":sha,"reviews":[review]}
            code,reviews=generate(bindings,manifest,sha)
            self.assertIn('Guard::point_index',code)
            self.assertEqual(len(reviews),1)
            with self.assertRaises(ValueError):generate(bindings,{**manifest,"reviews":[{**review,"guard":"none"}]},sha)
            with self.assertRaises(ValueError):generate(bindings,{**manifest,"archive_sha256":"b"*64},sha)
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            evidence={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sha,
                "selected":len(rows),"counts":{"object_compiled":len(rows)},"linked":False,"runtime_enabled":False},"results":results}
            source=root/"main.cpp";source.write_text("// disposable")
            staged=stage(archive,evidence,source,manifest)
            self.assertEqual(staged["owner_reviews"],reviews)
            self.assertEqual((root/"omni_discovery_owner.h").read_text(),code)
            from binding_codegen.native_link import inspect_exports
            exports="\n".join(f" {i+1} 0 00001000 {r['symbol']}" for i,r in enumerate(staged["exports"]))
            with self.assertRaises(ValueError):inspect_exports(staged,exports,"b"*64)
            exports+="\n 99 0 00001000 ob_owner_"+staged["owner_policy_sha256"]
            linked=inspect_exports(staged,exports,"b"*64)
            self.assertTrue(linked["owner_policy_verified"])
            self.assertEqual(linked["owner_reviews"],reviews)


    def test_generated_owner_header_compiles_and_guards_real_wrapper(self):
        import hashlib
        import shutil
        import subprocess
        if not shutil.which("g++"):self.skipTest("C++ compiler required")
        from binding_codegen.native_link import stage
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct PointObject { Vector GetReviewedPoint(Int32 i) const; };")
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            rows,_=plan(archive);row=rows[0]
            results,_=compile_plan(rows,lambda code,attempt:(True,"ok"))
            evidence={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sha,
                "selected":1,"counts":{"object_compiled":1},"linked":False,"runtime_enabled":False},"results":results}
            review={"id":row["id"],"signature":row["signature"],"review_id":"fixture",
                "argument_bounds":[[0,8]],"result_bounds":[-10,10],"guard":"point_index"}
            manifest={"schema_version":1,"archive_sha256":sha,"reviews":[review]}
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Int32=std::int32_t;
struct Vector {double x,y,z;};
struct BaseObject {};
struct PointObject {
    Vector GetReviewedPoint(Int32 i) const {return {double(i),2,3};}
};
struct PolygonObject {};
struct BaseDocument {};
struct BaseTime {};
struct BaseContainer {};
}
""")
            source=root/"main.cpp";source.write_text("// fixture")
            staged=stage(archive,evidence,source,manifest)
            source.write_text("""
#define __declspec(x)
#include "omni_discovery_owner.h"
#include <cassert>
int main() {
    using namespace omni;
    const auto& policy=ob_discovered::policies[0];
    typed_wire::Request request{};
    request.count=1;request.arguments[0]=std::int32_t(2);
    assert(discovery_owner::arguments(policy,request,4,0));
    cinema::PointObject object;
    ob_discovered::Receivers receiver{static_cast<const cinema::PointObject*>(&object)};
    native_call::Result result;
    assert(ob_discovered::invoke(policy.id,receiver,
        std::span<const native_call::Scalar>(request.arguments.data(),request.count),result)==native_call::Status::ok);
    assert(discovery_owner::result(policy,result));
    assert((std::get<std::array<double,3>>(result)[0]==2));
    request.arguments[0]=std::int32_t(4);
    assert(!discovery_owner::arguments(policy,request,4,0));
}
""")
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),
                str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)
            self.assertTrue(staged["owner_policy_sha256"])

    def test_compound_read_dispatch_compiles_and_executes(self):
        import shutil
        import subprocess
        from binding_codegen.discovery_dispatch import generate
        if not shutil.which("g++"):self.skipTest("C++ compiler required")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Float GetSample(const Vector& v, const Matrix& m) const; };")
            rows,_=plan(archive)
            generated,bindings=generate(rows)
            self.assertEqual(len(bindings),1)
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Float=double;
struct Vector {double x,y,z; Vector(double a,double b,double c):x(a),y(b),z(c){}};
struct Matrix {Vector off,v1,v2,v3; Matrix(Vector a,Vector b,Vector c,Vector d):off(a),v1(b),v2(c),v3(d){}};
struct BaseObject {Float GetSample(const Vector& v,const Matrix& m) const {return v.x+m.v3.z;}};
struct PointObject {};struct PolygonObject {};struct BaseDocument {};struct BaseTime {};struct BaseContainer {};
}
""")
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+generated+"""
#include <cassert>
int main() {
    using namespace omni::native_call;
    cinema::BaseObject obj;
    ob_discovered::Receivers receiver{static_cast<const cinema::BaseObject*>(&obj)};
    std::array<Scalar,2> args{VectorValue{2,3,4},MatrixValue{0,1,2,3,4,5,6,7,8,9,10,11}};
    Result result;
    assert(ob_discovered::invoke("ID",receiver,args,result)==Status::ok);
    assert((std::get<std::array<double,1>>(result)[0]==13));
    args[0]=std::int32_t(2);
    assert(ob_discovered::invoke("ID",receiver,args,result)==Status::invalid_arguments);
}
""".replace("ID",bindings[0]["id"]))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),
                str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)

    def test_static_factory_candidates_compile_with_exact_release_and_no_runtime_route(self):
        import shutil
        import subprocess
        from capability_registry.binding_discovery import candidates
        from binding_codegen.discovery_dispatch import generate,generate_mutations
        if not shutil.which("g++"):self.skipTest("C++ compiler required")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct Fixture { static Fixture* Alloc(Int32 n); static void Free(Fixture*& ptr); }; struct Unpaired { static Unpaired* Alloc(Int32 n); };")
            rows,_=plan(archive)
            self.assertEqual(len(rows),1)
            row=rows[0];self.assertEqual(row["family"],"factory")
            self.assertEqual(row["signature"],"Fixture::Alloc(Int32) static -> Fixture*")
            self.assertEqual(generate(rows)[1],[])
            self.assertEqual(generate_mutations(rows)[1],[])
            proposal=candidates(archive)[0][0]
            self.assertEqual(proposal["id"],row["id"])
            self.assertFalse(proposal["runtime_enabled"])
            self.assertEqual(proposal["binding_schema"]["result"]["ownership"],"detached_owned_hypothesis")
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Int32=std::int32_t;
struct Fixture {
    inline static int live=0;
    static Fixture* Alloc(Int32 n) {if(n<0)return nullptr; ++live;return new Fixture();}
    static void Free(Fixture*& ptr) {delete ptr;ptr=nullptr;--live;}
};
}
""")
            source=root/"main.cpp";token=row["id"][3:]
            source.write_text(render_batch(rows)+"""
#include <cassert>
int main() {
    assert(ob_batch_TOKEN::ob_batch_TOKEN(3)==1);
    assert(cinema::Fixture::live==0);
    assert(ob_batch_TOKEN::ob_batch_TOKEN(-1)==0);
}
""".replace("TOKEN",token))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),
                str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)


    def test_receiver_and_codec_families_are_generated_from_sdk(self):
        import shutil
        import subprocess
        from binding_codegen.discovery_dispatch import generate,generate_mutations
        from binding_codegen.discovery_owner import generate as owner_policy
        import hashlib
        if not shutil.which("g++"):self.skipTest("C++ compiler required")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct FutureSdkType { Bool IsReady(Bool gate) const; Int64 GetLarge() const; Float32 GetSmall() const; Float32 GetScaled(Float32 x, const Float32& y) const; void SetLarge(Int64 value); };")
            rows,_=plan(archive)
            reads,bindings=generate(rows);writes,mutations=generate_mutations(rows)
            self.assertEqual(len(bindings),4)
            self.assertEqual(len(mutations),1)
            self.assertEqual({r["receiver"] for r in bindings+mutations},{"FutureSdkType"})
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            read=bindings[0]
            with self.assertRaises(ValueError):
                owner_policy(bindings,{"schema_version":1,"archive_sha256":sha,"reviews":[{
                    "id":read["id"],"signature":read["signature"],"review_id":"fixture",
                    "argument_bounds":[],"result_bounds":[0,1],"guard":"none"}]},sha)
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Bool=bool;
using Int64=std::int64_t;
using Float32=float;
struct BaseObject {}; struct PointObject {}; struct PolygonObject {};
struct FutureSdkType {
    Int64 value=9223372036854775807LL;
    Bool IsReady(Bool gate) const {return gate;}
    Int64 GetLarge() const {return value;}
    Float32 GetSmall() const {return 1.25f;}
    Float32 GetScaled(Float32 x,const Float32& y) const {return x*y;}
    void SetLarge(Int64 v) {value=v;}
};
}
""")
            names={r["source"]["method"]:r["id"] for r in rows}
            source=root/"main.cpp"
            code="""
#include <cassert>
int main(){
    using namespace omni::native_call;
    cinema::FutureSdkType sdk;
    ob_discovered::Receivers receiver{static_cast<const cinema::FutureSdkType*>(&sdk)};
    ob_discovered_mutation::Receivers writer{&sdk};
    Result result;
    std::array<Scalar,1> args{true};
    assert(ob_discovered::invoke("READY",receiver,args,result)==Status::ok && std::get<bool>(result));
    args[0]=std::int32_t(1);
    assert(ob_discovered::invoke("READY",receiver,args,result)==Status::invalid_arguments);
    assert(ob_discovered::invoke("LARGE",receiver,{},result)==Status::ok);
    assert(std::get<Int64Value>(result).value==9223372036854775807LL);
    assert(ob_discovered::invoke("SMALL",receiver,{},result)==Status::ok);
    assert((std::get<std::array<double,1>>(result)[0]==1.25));
    std::array<Scalar,2> scaled{1.5,2.};
    assert(ob_discovered::invoke("SCALED",receiver,scaled,result)==Status::ok);
    assert((std::get<std::array<double,1>>(result)[0]==3.));
    for(double bad:{0.1,1.e100,1.e-100,16777217.}){
        scaled[1]=bad;
        assert(ob_discovered::invoke("SCALED",receiver,scaled,result)==Status::invalid_arguments);
    }
    args[0]=Int64Value{-9223372036854775807LL-1};
    assert(ob_discovered_mutation::invoke("SET_LARGE",writer,args)==Status::ok);
    assert(ob_discovered::invoke("LARGE",receiver,{},result)==Status::ok);
    assert(std::get<Int64Value>(result).value==-9223372036854775807LL-1);
    cinema::BaseObject unrelated;
    assert(ob_discovered::invoke("LARGE",ob_discovered::Receivers{static_cast<const cinema::BaseObject*>(&unrelated)},{},result)==Status::invalid_receiver);
}
"""
            for token,method in (("SET_LARGE","SetLarge"),("LARGE","GetLarge"),("READY","IsReady"),("SMALL","GetSmall"),("SCALED","GetScaled")):
                code=code.replace('"'+token+'"','"'+names[method]+'"')
            source.write_text(render_batch(rows)+"\n"+reads+"\n"+writes+code)
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)


    def test_generated_borrowed_result_requires_live_scoped_resolution(self):
        import shutil
        import subprocess
        from capability_registry.binding_discovery import candidates
        from binding_codegen.discovery_dispatch import generate
        if not shutil.which("g++"):self.skipTest("C++ compiler required")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct Target {}; struct Source { const Target* GetChild(Int32 i) const; Target** GetInvalid() const; const char* GetText() const; };")
            rows,_=plan(archive)
            self.assertEqual(len(rows),1)
            row=rows[0]
            self.assertEqual(row["signature"],"Source::GetChild(Int32) const -> const Target*")
            self.assertEqual(row["family"],"borrowed")
            self.assertEqual(generate(rows)[1],[])
            self.assertEqual(candidates(archive)[0][0]["binding_schema"]["result"]["ownership"],"borrowed_result_hypothesis")
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Int32=std::int32_t;
struct Target {};
struct Source { const Target* target=nullptr; const Target* GetChild(Int32 i) const {return i==1?target:nullptr;} };
}
""")
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"""
#include "omni_native_resources.h"
#include <cassert>
struct Doc {};
int main(){
    using namespace omni::native_call;
    Doc doc,other;
    cinema::Target live,foreign;
    cinema::Source source{&live};
    using Receivers=std::variant<const cinema::Source*,const cinema::Target*>;
    Receivers receiver{static_cast<const cinema::Source*>(&source)};
    ResourceLeases<Doc,const cinema::Target*> leases(&doc);
    auto guard=[&](const Doc*,const cinema::Target* p){return p==&live;};
    auto resolve=[&](const cinema::Target* p,ResourceValue& id){return leases.issue(&doc,p,guard,id)==Status::ok;};
    using Binding=ob_batch_TOKEN::ScopedBinding;
    std::array<Scalar,1> args{std::int32_t(1)};
    Result result;
    assert(Binding::invoke(receiver,args,resolve,result)==Status::ok);
    auto id=std::get<ResourceValue>(result);
    const cinema::Target* pointer=nullptr;
    assert(id.id&&leases.resolve(&doc,id,guard,pointer)==Status::ok&&pointer==&live);
    assert(leases.resolve(&other,id,guard,pointer)==Status::invalid_receiver);
    assert(leases.invalidate(&doc)==Status::ok&&leases.resolve(&doc,id,guard,pointer)==Status::invalid_receiver);
    source.target=&foreign;
    assert(Binding::invoke(receiver,args,resolve,result)==Status::failed);
    args[0]=std::int32_t(0);
    assert(Binding::invoke(receiver,args,resolve,result)==Status::ok&&!std::get<ResourceValue>(result).id);
    args[0]=true;
    assert(Binding::invoke(receiver,args,resolve,result)==Status::invalid_arguments);
}
""".replace("TOKEN",row["id"][3:]))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)

    def test_generated_managed_borrowed_dispatch(self):
        import shutil
        import subprocess
        from binding_codegen.discovery_dispatch import generate_borrowed
        from binding_codegen.discovery_owner import generate as owner_policy
        from capability_registry.scene_catalog import SCENE_LIMIT
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { const BaseObject* GetRelated() const; }; struct Other { const BaseObject* GetRelated() const; };")
            rows,_=plan(archive)
            code,bindings=generate_borrowed(rows)
            self.assertEqual(len(bindings),1)
            row=bindings[0];self.assertEqual(row["receiver"],"BaseObject")
            manifest={"schema_version":1,"archive_sha256":"a"*64,"reviews":[
                {"id":row["id"],"signature":row["signature"],"review_id":"fixture",
                "argument_bounds":[],"result_bounds":[0,SCENE_LIMIT],"guard":"none"}]}
            policy,reviews=owner_policy(bindings,manifest,"a"*64)
            self.assertIn("Value::resource",policy)
            self.assertEqual(reviews[0]["result_type"],"managed_resource")
            manifest["reviews"][0]["result_bounds"]=[0,1]
            with self.assertRaises(ValueError):owner_policy(bindings,manifest,"a"*64)
            if not shutil.which("g++"):self.skipTest("C++ compiler required")
            (root/"c4d.h").write_text("""
#pragma once
namespace cinema {
struct BaseObject {const BaseObject* p=nullptr;const BaseObject* GetRelated() const{return p;}};
struct PointObject {};struct PolygonObject {};
struct Other {const BaseObject* GetRelated() const{return nullptr;}};
}
""")
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+code+"""
#include <cassert>
int main(){
    using namespace omni::native_call;
    cinema::BaseObject a,b,c;a.p=&b;
    ob_discovered_borrowed::Receivers receiver{static_cast<const cinema::BaseObject*>(&a)};
    auto resolve=[&](const cinema::BaseObject* ptr,ResourceValue& id){if(ptr!=&b)return false;id.id=4;return true;};
    Result result;
    assert(ob_discovered_borrowed::invoke("TOKEN",receiver,{},resolve,result)==Status::ok);
    assert(std::get<ResourceValue>(result).id==4);
    a.p=&c;
    assert(ob_discovered_borrowed::invoke("TOKEN",receiver,{},resolve,result)==Status::failed);
    a.p=nullptr;
    assert(ob_discovered_borrowed::invoke("TOKEN",receiver,{},resolve,result)==Status::ok);
    assert(std::get<ResourceValue>(result).id==0);
}
""".replace("TOKEN",row["id"]))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)

    def test_managed_material_and_list_node_binding_families(self):
        from binding_codegen.discovery_dispatch import generate_borrowed,generate
        from binding_codegen.discovery_owner import generate as owner_policy
        from capability_registry.scene_catalog import SCENE_LIMIT
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseList2D { Int32 GetType() const; const BaseList2D* GetRelated() const; }; struct BaseMaterial { const BaseMaterial* GetRelated() const; Int32 GetCount() const; };")
            rows,_=plan(archive)
            _,reads=generate(rows)
            _,borrowed=generate_borrowed(rows)
            self.assertEqual({r["receiver"] for r in borrowed},{"BaseMaterial","BaseList2D"})
            items=[{"id":r["id"],"signature":r["signature"],"review_id":"fixture",
                "argument_bounds":[],"result_bounds":[0,SCENE_LIMIT] if r["result_type"]=="managed_resource" else [0,100],"guard":"none"}
                for r in reads+borrowed]
            code,reviewed=owner_policy(reads+borrowed,{"schema_version":1,"archive_sha256":"a"*64,"reviews":items},"a"*64)
            self.assertEqual(len(reviewed),4)
            self.assertIn("Receiver::material",code)
            self.assertIn("Receiver::list_node",code)

    def test_counted_buffer_family_is_generated_and_requires_count_review(self):
        import shutil
        import subprocess
        from binding_codegen.discovery_dispatch import generate_buffers
        from binding_codegen.discovery_owner import generate as owner_policy
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct PointObject { const Vector* GetPoints() const; };")
            rows,_=plan(archive);self.assertEqual(len(rows),1)
            dispatch,bindings=generate_buffers(rows);self.assertEqual(len(bindings),1)
            row=bindings[0]
            review={"id":row["id"],"signature":row["signature"],"review_id":"fixture",
                "argument_bounds":[[0,10000],[1,100]],"result_bounds":[-100,100],"guard":"point_buffer"}
            manifest={"schema_version":1,"archive_sha256":"a"*64,"reviews":[review]}
            code,reviewed=owner_policy(bindings,manifest,"a"*64)
            self.assertIn("Guard::point_buffer",code)
            self.assertIn("Value::real_buffer",code)
            for invalid in ({**review,"guard":"bounded_values"},{**review,"argument_bounds":[[0,100],[1,2000]]}):
                with self.assertRaises(ValueError):owner_policy(bindings,{**manifest,"reviews":[invalid]},"a"*64)
            if not shutil.which("g++"):self.skipTest("C++ compiler required")
            (root/"c4d.h").write_text("""
#pragma once
namespace cinema {
struct Vector {double x,y,z;};
struct BaseObject {};struct PolygonObject {};
struct PointObject {
    Vector data[2]={{1,2,3},{4,5,6}};
    const Vector* GetPoints()const{return data;}
};
}
""")
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+dispatch+"""
#include <cassert>
int main(){
    using namespace omni::native_call;
    cinema::PointObject object;
    ob_discovered_buffer::Receivers receiver{static_cast<const cinema::PointObject*>(&object)};
    std::array<Scalar,2> args{std::int32_t(1),std::int32_t(1)};
    Result result;
    assert(ob_discovered_buffer::invoke("TOKEN",receiver,args,2,result)==Status::ok);
    assert((std::get<RealBuffer>(result).values==std::vector<double>{4,5,6}));
    args[1]=std::int32_t(2);
    assert(ob_discovered_buffer::invoke("TOKEN",receiver,args,2,result)==Status::invalid_arguments);
    assert(ob_discovered_buffer::invoke("TOKEN",receiver,args,0,result)==Status::invalid_arguments);
}
""".replace("TOKEN",row["id"]))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)

    def test_specialized_object_receiver_review(self):
        import hashlib
        from binding_codegen.discovery_dispatch import generate as dispatch,generate_buffers
        from binding_codegen.discovery_owner import generate
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct C4DAtom { Int32 GetState() const; }; struct Material { Int32 GetSize() const; }; struct InstanceObject { Float GetSize() const; }; struct GeListNode { Int32 GetFlags() const; }; struct CameraObject { Float GetLens() const; }; struct SplineObject { Int32 GetSegmentCount() const; const Vector* GetPoints() const; };")
            sha=hashlib.sha256(archive.read_bytes()).hexdigest()
            rows,_=plan(archive)
            bindings=dispatch(rows)[1]+generate_buffers(rows)[1]
            self.assertEqual(len(bindings),7)
            manifest={"schema_version":1,"archive_sha256":sha,"reviews":[]}
            self.assertEqual(generate(bindings,manifest,sha)[1],[])
            for row in bindings:
                buffer=row.get("projection")=="counted_slice"
                manifest["reviews"].append({"id":row["id"],"signature":row["signature"],"review_id":"fixture",
                    "argument_bounds":[[0,100],[1,100]] if buffer else [],"result_bounds":[0,100],
                    "guard":"point_buffer" if buffer else "none"})
            code,reviews=generate(bindings,manifest,sha)
            self.assertEqual(len(reviews),7)
            self.assertIn("Receiver::standard_material",code)
            self.assertIn("Receiver::atom",code)
            self.assertIn("Receiver::instance",code)
            self.assertIn("Receiver::list_member",code)
            self.assertIn("Receiver::camera",code)
            self.assertIn("Receiver::spline",code)
            manifest["reviews"][-1]["guard"]="polygon_buffer"
            with self.assertRaises(ValueError):generate(bindings,manifest,sha)

    def test_line_object_review(self):
        from binding_codegen.discovery_dispatch import generate_buffers
        from binding_codegen.discovery_owner import generate
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/line.h",
                    "struct LineObject { const Segment* GetSegmentR() const; const Vector* GetPointR() const; };")
            bindings=generate_buffers(plan(archive)[0])[1]
            self.assertEqual(len(bindings),2)
            for b in bindings:
                review={"id":b["id"],"signature":b["signature"],"review_id":"fixture",
                    "argument_bounds":[[0,100],[1,100]],"result_bounds":[-100,100],
                    "guard":"segment_buffer" if b["components"]==2 else "point_buffer"}
                manifest={"schema_version":1,"archive_sha256":"a"*64,"reviews":[review]}
                self.assertIn("Receiver::line",generate(bindings,manifest,"a"*64)[0])
                review["guard"]="tangent_buffer"
                with self.assertRaises(ValueError):generate(bindings,manifest,"a"*64)

    def test_spline_counted_arrays_have_distinct_guards(self):
        import shutil
        import subprocess
        from binding_codegen.discovery_dispatch import generate_buffers
        from binding_codegen.discovery_owner import generate
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/spline.h",
                    "struct SplineObject { const Segment* GetFixtureSegmentR() const; const Tangent* GetFixtureTangentR() const; };")
            rows,_=plan(archive)
            dispatch,bindings=generate_buffers(rows)
            self.assertEqual(len(bindings),2)
            ids={}
            for binding in bindings:
                kind="segment" if binding["components"]==2 else "tangent"
                ids[kind]=binding["id"]
                review={"id":binding["id"],"signature":binding["signature"],"review_id":"fixture",
                        "argument_bounds":[[0,100],[1,100]],"result_bounds":[-100,100],"guard":kind+"_buffer"}
                manifest={"schema_version":1,"archive_sha256":"a"*64,"reviews":[review]}
                self.assertIn("Guard::"+kind+"_buffer",generate(bindings,manifest,"a"*64)[0])
                for wrong in ("point_buffer","polygon_buffer","bounded_values"):
                    review["guard"]=wrong
                    with self.assertRaises(ValueError):generate(bindings,manifest,"a"*64)
            if not shutil.which("g++"):self.skipTest("C++ compiler required")
            (root/"c4d.h").write_text("""
#pragma once
namespace cinema {
struct BaseObject {}; struct PointObject {}; struct PolygonObject {};
struct Vector {double x,y,z;};
struct Tangent {Vector vl,vr;};
struct Segment {int cnt; bool closed;};
struct SplineObject {
    Segment segment{4,true};
    Tangent tangent{{-1,-2,-3},{1,2,3}};
    const Segment* GetFixtureSegmentR()const{return &segment;}
    const Tangent* GetFixtureTangentR()const{return &tangent;}
};
}
""")
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+dispatch+"""
#include <cassert>
int main(){
    using namespace omni::native_call;
    const cinema::SplineObject spline;
    ob_discovered_buffer::Receivers receiver{&spline};
    std::array<Scalar,2> args{std::int32_t(0),std::int32_t(1)};
    Result out;
    assert(ob_discovered_buffer::invoke("SEG",receiver,args,1,out)==Status::ok);
    assert((std::get<IndexBuffer>(out).values==std::vector<std::int32_t>{4,1}));
    assert(ob_discovered_buffer::invoke("TAN",receiver,args,1,out)==Status::ok);
    assert((std::get<RealBuffer>(out).values==std::vector<double>{-1,-2,-3,1,2,3}));
    assert(ob_discovered_buffer::invoke("TAN",receiver,args,0,out)==Status::invalid_arguments);
}
""".replace("SEG",ids["segment"]).replace("TAN",ids["tangent"]))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(root/"fixture")],check=True,timeout=60)
            subprocess.run([str(root/"fixture")],check=True,timeout=10)
