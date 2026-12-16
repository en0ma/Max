"""Compile generated wrappers and exercise the actual native dispatch over OB03.

The SDK and owner policies here are synthetic; no licensed host is involved.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from binding_codegen.native_batch import plan,render_batch,compile_plan
from binding_codegen.discovery_dispatch import generate
from binding_codegen.native_link import inspect_exports
from capability_registry.native_admission import compile_admission,SCOPE
from capability_registry.dispatcher import Dispatcher
from capability_registry.linker import Context,Linker
from host.cinema4d.native_wire import WireReadBackend

@unittest.skipUnless(shutil.which("g++") and shutil.which("nm"),"C++ fixture tools required")
class DiscoveryExecutionTests(unittest.TestCase):
    def test_generated_native_execution_with_exact_linked_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h",
                    "struct BaseObject { Float GetValue(Int32 i, Float v) const; Vector GetPosition() const; Bool IsReady(Bool gate) const; };")
            sdk=hashlib.sha256(archive.read_bytes()).hexdigest()
            rows,_=plan(archive)
            self.assertEqual(len(rows),3)
            dispatch,bindings=generate(rows)
            self.assertEqual(len(bindings),3)
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Int32=std::int32_t;
using Bool=bool;
using Float=double;
struct Vector { double x,y,z; };
struct BaseObject {
    Float GetValue(Int32 i,Float v) const {return i+v;}
    Vector GetPosition() const {return {1,2,3};}
    Bool IsReady(Bool gate) const {return gate;}
};
struct PointObject {};
struct PolygonObject {};
struct BaseDocument {};
struct BaseTime {};
struct BaseContainer {};
}
""")
            def compile_batch(code,attempt):
                source=root/f"batch-{attempt}.cpp";source.write_text(code)
                proc=subprocess.run(["g++","-std=c++20","-I",str(root),"-c",str(source),"-o",str(source.with_suffix(".o"))],
                    capture_output=True,text=True,timeout=30)
                return proc.returncode==0,"fixture_compile_failure"
            results,_=compile_plan(rows,compile_batch)
            self.assertTrue(all(r["status"]=="object_compiled" for r in results))
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+dispatch+"""
#include "omni_typed_wire.h"
#include <iostream>
#include <iterator>
#include <vector>
int main() {
    using namespace omni;
    std::vector<std::uint8_t> input;
    for(char c; std::cin.get(c);) {
        if(input.size()>=typed_wire::max_request)return 1;
        input.push_back(static_cast<std::uint8_t>(c));
    }
    cinema::BaseObject object;
    typed_wire::Response response;
    auto owner=[&](const typed_wire::Request& request,native_call::Result& result) {
        if(request.receiver!=7 || request.sequence==0)return native_call::Status::invalid_receiver;
        // Trusted fixture policy permits only the two generated read routes.
        // The typed binding checks exact arity/types before calling the SDK.
        ob_discovered::Receivers receiver{static_cast<const cinema::BaseObject*>(&object)};
        return ob_discovered::invoke(request.identity(),receiver,
            std::span<const native_call::Scalar>(request.arguments.data(),request.count),result);
    };
    if(!typed_wire::exchange(input,owner,response))return 2;
    std::cout.write(reinterpret_cast<const char*>(response.bytes.data()),static_cast<std::streamsize>(response.size));
    return std::cout?0:3;
}
""")
            binary=root/"native-fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),
                str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            binary_hash=hashlib.sha256(binary.read_bytes()).hexdigest()
            # Independently inspect the compiled fixture's real native symbols.
            symbols=subprocess.check_output(["nm","-g",str(binary)],text=True,timeout=15)
            actual={line.split()[-1] for line in symbols.splitlines() if line.split()}
            staged={"archive_sha256":sdk,"runtime_enabled":False,"dispatch_candidates":bindings,
                "exports":[{"id":r["id"],"signature":r["signature"],"symbol":"ob_batch_"+r["id"][3:]} for r in rows]}
            export_text="\n".join(f" {i+1} 0 00001000 {row['symbol']}" for i,row in enumerate(staged["exports"]) if row["symbol"] in actual)
            linked=inspect_exports(staged,export_text,binary_hash)
            self.assertEqual(linked["report"]["verified"],3)
            objects={"report":{"evidence":"real_sdk_batch_object_compilation","archive_sha256":sdk,
                "selected":3,"counts":{"object_compiled":3},"linked":False,"runtime_enabled":False},"results":results}
            namespace="a"*32;resource=namespace+":7"
            def exchange(raw):
                return subprocess.run([str(binary)],input=raw,capture_output=True,check=True,timeout=10).stdout
            backend=WireReadBackend(namespace,bindings,lambda kind,r,signature,args:kind=="BaseObject" and r==resource,exchange)
            value_id=next(r["id"] for r in rows if "::GetValue(" in r["signature"])
            boolean_id=next(r["id"] for r in rows if "::IsReady(" in r["signature"])
            def observe(ident,receiver,args):
                return [args[0]+args[1]] if ident==value_id else [args[0]] if ident==boolean_id else [1,2,3]
            manifest={"schema_version":1,"archive_sha256":sdk,"binary_sha256":binary_hash,"host_build":"synthetic-sdk",
                "reviews":[{"id":r["id"],"signature":r["signature"],"review_id":"synthetic-review",
                    "argument_bounds":[[0,10],[0,10]] if r["id"]==value_id else [[False,True]] if r["id"]==boolean_id else [],
                    "result_bounds":[False,True] if r["id"]==boolean_id else [0,100]} for r in rows]}
            inventory,routes,handlers=compile_admission(archive,objects,linked,manifest,(sdk,"synthetic-sdk",binary_hash),
                namespace=namespace,backend=backend,observer=observe)
            dispatcher=Dispatcher(Linker(inventory,routes,acceptance_mode=True),handlers)
            context=Context(sdk,"synthetic-sdk",binary_hash,"fixture",SCOPE,
                frozenset({"effect:read"}|{"capability:"+r["id"] for r in rows}),True)
            dispatcher.open_session("fixture",lambda:context)
            for i,r in enumerate(rows):
                args=[2,1.25] if r["id"]==value_id else [True] if r["id"]==boolean_id else []
                request=json.dumps({"id":str(i),"capability":r["id"],"effect":"read",
                    "arguments":{"receiver_id":resource,"arguments":args}}).encode()
                future=dispatcher.submit("fixture",request);dispatcher.pump()
                result=future.result()
                self.assertEqual(result["status"],"verified",result)
                self.assertEqual(result["result"]["value"],observe(r["id"],resource,args))
            self.assertEqual(backend.sequence,3)
            from host.cinema4d.discovery_mcp import schemas
            inputs,outputs=schemas(next(r for r in inventory["capabilities"] if r["id"]==boolean_id))
            self.assertEqual(inputs["properties"]["arguments"]["prefixItems"][0],{"type":"boolean","enum":[False,True]})
            self.assertEqual(outputs["properties"]["value"]["items"],{"type":"boolean","enum":[False,True]})
