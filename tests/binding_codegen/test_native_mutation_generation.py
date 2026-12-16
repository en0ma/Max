import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import zipfile
from binding_codegen.native_batch import plan,render_batch
from binding_codegen.discovery_dispatch import generate_mutations

@unittest.skipUnless(shutil.which("g++"),"C++ fixture compiler required")
class NativeMutationGenerationTests(unittest.TestCase):
    def test_compound_mutations_compile_and_invoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"sdk.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("cinema.framework/source/fixture.h","struct BaseObject { void SetExample(Int32 i, const Vector& v); void SetExampleMatrix(const Matrix& m); };")
            rows,_=plan(archive)
            generated,bindings=generate_mutations(rows)
            self.assertEqual(len(bindings),2)
            (root/"c4d.h").write_text("""
#pragma once
#include <cstdint>
namespace cinema {
using Int32=std::int32_t;
struct Vector {double x,y,z; Vector(double a,double b,double c):x(a),y(b),z(c){}};
struct Matrix {Vector off,v1,v2,v3; Matrix(Vector a,Vector b,Vector c,Vector d):off(a),v1(b),v2(c),v3(d){}};
struct BaseObject {
    double value=0;
    void SetExample(Int32 i,const Vector& v) {value=i+v.x;}
    void SetExampleMatrix(const Matrix& m) {value=m.v3.z;}
};
struct PointObject {};struct PolygonObject {};struct BaseDocument {};struct BaseTime {};struct BaseContainer {};
}
""")
            a=next(r["id"] for r in bindings if "::SetExample(" in r["signature"])
            b=next(r["id"] for r in bindings if "::SetExampleMatrix(" in r["signature"])
            source=root/"main.cpp"
            source.write_text(render_batch(rows)+"\n"+generated+"""
#include "omni_typed_wire.h"
#include <cassert>
int main() {
    using namespace omni;
    cinema::BaseObject obj;
    ob_discovered_mutation::Receivers receiver{&obj};
    std::array<native_call::Scalar,2> args{std::int32_t(2),native_call::VectorValue{3,4,5}};
    assert(ob_discovered_mutation::invoke("ID_A",receiver,args)==native_call::Status::ok);
    assert(obj.value==5);
    std::array<native_call::Scalar,1> matrix{native_call::MatrixValue{0,1,2,3,4,5,6,7,8,9,10,11}};
    assert(ob_discovered_mutation::invoke("ID_B",receiver,matrix)==native_call::Status::ok);
    assert(obj.value==11);
    std::array<std::uint8_t,129> frame{};
    typed_wire::put(frame,0,0x3330424f,4);typed_wire::put(frame,4,1,4);typed_wire::put(frame,24,1,4);
    frame[28]=1;frame[32]=4;
    for(std::size_t i=0;i<12;++i)typed_wire::put(frame,33+i*8,std::bit_cast<std::uint64_t>(double(i)),8);
    typed_wire::Request request;
    assert(typed_wire::decode(frame,request));
    assert(ob_discovered_mutation::invoke("ID_B",receiver,std::span<const native_call::Scalar>(request.arguments.data(),request.count))==native_call::Status::ok);
    assert(obj.value==11);
    matrix[0]=native_call::MatrixValue{std::numeric_limits<double>::infinity()};
    assert(ob_discovered_mutation::invoke("ID_B",receiver,matrix)==native_call::Status::invalid_arguments);
    assert(obj.value==11);
}
""".replace("ID_A",a).replace("ID_B",b))
            include=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source"
            binary=root/"fixture"
            proc=subprocess.run(["g++","-std=c++20","-Wall","-Wextra","-Werror","-I",str(root),"-I",str(include),str(source),"-o",str(binary)],capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            subprocess.run([str(binary)],check=True,timeout=10)
