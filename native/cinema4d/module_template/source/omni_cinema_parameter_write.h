#pragma once
#include "omni_cinema_parameters.h"
#include "omni_parameter_write.h"
#if __has_include("description/ocube.h")
#include "description/ocube.h"
#elif __has_include("ocube.h")
#include "ocube.h"
#elif __has_include("c4d_objects/description/ocube.h")
#include "c4d_objects/description/ocube.h"
#else
#error Cube description header unavailable
#endif

namespace omni {
// Deliberately restricted to an isolated document created by this probe.
// Never pass an artist document or arbitrary plugin parameter to this policy.
struct ScratchCubeWrite {
    BaseDocument* doc;
    const DescID& id;
    BaseObject* cube() const {
        auto* o=doc->GetFirstObject();
        return o && o->GetType()==Ocube && !o->GetNext() ? o : nullptr;
    }
    bool read(Value& out) const {
        auto* o=cube();
        GeData data;
        if(!o || !o->GetParameter(id,data,DESCFLAGS_GET::NONE) || data.GetType()!=DA_VECTOR) return false;
        out=convert_value(data);
        return writable_value(out);
    }
    bool begin() {
        auto* o=cube();
        if(!o || !doc->StartUndo()) return false;
        if(doc->AddUndo(UNDOTYPE::CHANGE,o)) return true;
        doc->EndUndo();
        return false;
    }
    bool write(const Value& v) {
        auto* o=cube();
        if(!o || v.kind!=ValueKind::vector3 || !writable_value(v)) return false;
        const auto& x=v.numbers;
        if(x[0]<1 || x[1]<1 || x[2]<1 || x[0]>10000 || x[1]>10000 || x[2]>10000) return false;
        return o->SetParameter(id,GeData(Vector(x[0],x[1],x[2])),DESCFLAGS_SET::NONE);
    }
    bool finish() { return doc->EndUndo(); }
    bool undo() { return doc->DoUndo(); }
};
struct ScratchDocumentGuard {
    BaseDocument* doc=BaseDocument::Alloc();
    ScratchDocumentGuard()=default;
    ScratchDocumentGuard(const ScratchDocumentGuard&)=delete;
    ScratchDocumentGuard& operator=(const ScratchDocumentGuard&)=delete;
    ~ScratchDocumentGuard() { if(doc) BaseDocument::Free(doc); }
};
inline bool scratch_parameter_write_smoke() {
    if(!GeIsMainThread()) return false;
    ScratchDocumentGuard scratch;
    if(!scratch.doc) return false;
    auto* cube=BaseObject::Alloc(Ocube);
    if(!cube) return false;
    // InsertObject transfers ownership to the scratch document.
    scratch.doc->InsertObject(cube,nullptr,nullptr);
    const DescID id=ConstDescID(DescLevel(PRIM_CUBE_LEN));
    ScratchCubeWrite p{scratch.doc,id};
    Value initial;
    if(!p.read(initial)) return false;
    const Value desired= same_value(initial,vector_value(20,30,40))
        ? vector_value(40,50,60) : vector_value(20,30,40);
    if(guarded_write(p,initial,desired)!=WriteStatus::applied) return false;
    Value actual;
    if(!p.read(actual) || !same_value(actual,desired)) return false;
    // Re-resolve after undo: never assume the old object pointer survived.
    if(!p.undo() || !p.read(actual) || !same_value(actual,initial)) return false;
    return true;
}
}
