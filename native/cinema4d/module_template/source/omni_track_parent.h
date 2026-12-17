#pragma once
#include "omni_resource_path.h"
namespace omni::external {
// Nested track parents are private to track leases. Their original public
// tag/shader handles still expire at the next mutation.
struct TrackParent {
    std::uint32_t root=0,id=0;
    native_call::MembershipPath<BaseShader> shader;
    native_call::MembershipPath<BaseTag> tag;
    static BaseTag* next_tag(BaseTag* t){return t->GetNext();}
    static BaseTag* no_child(BaseTag*){return nullptr;}
    static BaseShader* next_shader(BaseShader* s){return s->GetNext();}
    static BaseShader* child_shader(BaseShader* s){return s->GetDown();}
    bool append(Scope& scope)const{
        const auto* entry=scope.get(root);
        if(!entry||scope.get(id))return false;
        BaseList2D* node=nullptr;
        if(!shader.indexes.empty())node=shader.resolve(entry->node->GetFirstShader(),next_shader,child_shader);
        else if(entry->object)node=tag.resolve(entry->object->GetFirstTag(),next_tag,no_child);
        if(!node||node->GetDocument()!=entry->node->GetDocument())return false;
        scope.entries.push_back({node,nullptr,nullptr,root,id});
        return true;
    }
};
}
