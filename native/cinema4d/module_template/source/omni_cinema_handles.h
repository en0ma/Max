#pragma once
#include "c4d.h"
#include "omni_handle_scope.h"

namespace omni {
struct CinemaObjectPolicy {
    using Link=cinema::BaseLink*;
    using Object=cinema::BaseObject;
    using Document=cinema::BaseDocument;
    bool belongs(Document* doc,Object* obj) const { return obj->GetDocument()==doc; }
    Link make(Object* obj) const {
        auto* link=cinema::BaseLink::Alloc();
        if(link) link->SetLink(obj);
        return link;
    }
    void free(Link& link) const { cinema::BaseLink::Free(link); }
    Object* resolve(Document* doc,Link link) const {
        // BaseLink performs document/type-aware resolution. Never use ForceGetLink.
        return static_cast<Object*>(link->GetLink(doc,cinema::Obase));
    }
};
using CinemaObjectScope=HandleScope<CinemaObjectPolicy,64>;
}
