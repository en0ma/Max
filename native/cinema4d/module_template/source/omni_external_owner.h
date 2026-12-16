#pragma once
// External document owner: no synthetic names, root or managed-kind requirement.
// IDs are session-local traversal identities, never pointers or persisted claims.
#include "omni_generated_external.h"
#include "omni_native_artifacts.h"
#include <vector>
#include "maxon/nodesgraph.h"
namespace omni::external {
using native_call::Status;
using native_call::Result;
using native_call::ResourceValue;
using native_call::VectorValue;
using native_call::VoidValue;
using native_call::TextValue;
using native_call::valid_arg;
namespace fs=std::filesystem;
constexpr std::uint32_t document_receiver=0x7fffffffu;
constexpr std::size_t max_elements=1024;
struct Element {
    BaseList2D* node=nullptr;
    BaseObject* object=nullptr;
    BaseMaterial* material=nullptr;
    std::uint32_t parent=0;
};
struct Scope {
    std::vector<Element> entries;
    bool objects(BaseObject* first,std::uint32_t parent,unsigned depth) {
        if(depth>64)return false;
        for(auto* p=first;p;p=p->GetNext()) {
            if(entries.size()>=max_elements||identity(p))return false;
            entries.push_back({p,p,nullptr,parent});
            if(p->GetDown()&&!objects(p->GetDown(),static_cast<std::uint32_t>(entries.size()),depth+1))return false;
        }
        return true;
    }
    bool collect(BaseDocument* doc) {
        if(!doc||!objects(doc->GetFirstObject(),0,0))return false;
        for(auto* p=doc->GetFirstMaterial();p;p=p->GetNext()) {
            if(entries.size()>=max_elements||identity(p))return false;
            entries.push_back({p,nullptr,p,0});
        }
        return true;
    }
    std::uint32_t identity(const BaseList2D* p)const {
        if(!p)return 0;
        for(std::size_t i=0;i<entries.size();++i)if(entries[i].node==p)return static_cast<std::uint32_t>(i+1);
        return 0;
    }
    const Element* get(std::uint32_t i)const{return i&&i<=entries.size()?&entries[i-1]:nullptr;}
    bool same_members(const Scope& other)const {
        if(entries.size()!=other.entries.size())return false;
        for(std::size_t i=0;i<entries.size();++i)
            if(entries[i].node!=other.entries[i].node||entries[i].parent!=other.entries[i].parent)return false;
        return true;
    }
};
inline VectorValue copied(const Vector& v){return {v.x,v.y,v.z};}
inline bool near(double a,double b){return std::isfinite(a)&&std::isfinite(b)&&std::abs(a-b)<=1e-7+1e-12*std::abs(a);}
inline bool equal_vector(const VectorValue& a,const VectorValue& b){
    for(std::size_t i=0;i<3;++i)if(!near(a[i],b[i]))return false;
    return true;
}
struct Observation {
    struct Row {
        maxon::String name;
        Int32 type=0;
        std::uint32_t parent=0;
        bool object=false;
        VectorValue pos{},rot{},scale{};
    };
    std::vector<Row> rows;
    Int32 fps=0;double seconds=0;
    bool collect(BaseDocument* doc,const Scope& scope){
        fps=doc->GetFps();seconds=doc->GetTime().Get();
        if(!std::isfinite(seconds)||fps<=0)return false;
        for(const auto& item:scope.entries){
            Row row;
            row.name=item.node->GetName();row.type=item.node->GetType();row.parent=item.parent;row.object=item.object!=nullptr;
            if(item.object){
                row.pos=copied(item.object->GetRelPos());row.rot=copied(item.object->GetRelRot());row.scale=copied(item.object->GetRelScale());
                if(!equal_vector(row.pos,row.pos)||!equal_vector(row.rot,row.rot)||!equal_vector(row.scale,row.scale))return false;
            }
            rows.push_back(std::move(row));
        }
        return true;
    }
    bool equal(const Observation& other)const{
        if(fps!=other.fps||!near(seconds,other.seconds)||rows.size()!=other.rows.size())return false;
        for(std::size_t i=0;i<rows.size();++i){
            const auto& a=rows[i];const auto& b=other.rows[i];
            if(a.name!=b.name||a.type!=b.type||a.parent!=b.parent||a.object!=b.object||
               !equal_vector(a.pos,b.pos)||!equal_vector(a.rot,b.rot)||!equal_vector(a.scale,b.scale))return false;
        }
        return true;
    }
};
} // namespace omni::external
#include "omni_external_graph.h"
namespace omni::external {
class Owner {
    BaseDocument* doc;
    fs::path directory;
    Scope initial;
    GraphOwner graphs;
    bool ready=false,saved=false;
    Status resource(const Scope& scope,const BaseList2D* p,Result& out){
        const auto id=scope.identity(p);
        if(p&&!id)return Status::failed;
        out=ResourceValue{id};return Status::ok;
    }
    bool save(const Scope& scope){
        Observation before,after,current;
        if(saved||!before.collect(doc,scope)||!graphs.verify(scope))return false;
        const auto temp=directory/"external-staged.c4d",target=directory/"external-result.c4d";
        if(fs::exists(temp)||fs::is_symlink(temp)||fs::exists(target)||fs::is_symlink(target))return false;
        const Filename path(temp.string().c_str());
        if(!SaveDocument(doc,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT)||
           !fs::is_regular_file(temp)||fs::is_symlink(temp)||!fs::file_size(temp)||fs::file_size(temp)>512ull*1024*1024)return false;
        auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
        if(!loaded)return false;
        Scope reloaded;
        const bool same=reloaded.collect(loaded)&&after.collect(loaded,reloaded)&&before.equal(after)&&graphs.verify(reloaded);
        BaseDocument::Free(loaded);
        Scope live;
        if(!same||!live.collect(doc)||!initial.same_members(live)||!current.collect(doc,live)||!before.equal(current)||!graphs.verify(live))return false;
        fs::rename(temp,target);saved=true;return true;
    }
public:
    Owner(BaseDocument* document,const fs::path& workspace):doc(document),directory(workspace){ready=initial.collect(doc);}
    bool valid()const{return ready;}
    bool complete()const{return saved;}
    Status invoke(const typed_wire::Request& r,Result& out){
        if(!GeIsMainThread()||!ready||saved)return Status::failed;
        const auto* policy=find(r.identity());
        if(!policy)return Status::unknown_signature;
        Scope scope;
        if(!scope.collect(doc)||!initial.same_members(scope))return Status::failed;
        const auto method=policy->method;
        if(method==Method::get_graph||method==Method::graph_root||method==Method::graph_id||method==Method::graph_kind||
           method==Method::graph_find||method==Method::graph_ports||method==Method::graph_get_real||method==Method::graph_set_real||
           method==Method::graph_child_at||method==Method::graph_connectable||method==Method::graph_connect||
           method==Method::graph_wires)return graphs.invoke(scope,method,r,out);
        const bool document=method==Method::first_object||method==Method::first_material||
            method==Method::save_copy||method==Method::get_time||method==Method::set_time;
        if(document){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(method==Method::set_time){
                if(r.count!=1||!valid_arg<double>(r.arguments[0]))return Status::invalid_arguments;
                const auto v=std::get<double>(r.arguments[0]);
                if(v<0||v>3600)return Status::invalid_arguments;
                graphs.invalidate();
                doc->SetTime(BaseTime(v));
                if(!near(doc->GetTime().Get(),v))return Status::failed;
                out=VoidValue{};return Status::ok;
            }
            if(r.count)return Status::invalid_arguments;
            if(method==Method::first_object)return resource(scope,doc->GetFirstObject(),out);
            if(method==Method::first_material)return resource(scope,doc->GetFirstMaterial(),out);
            if(method==Method::get_time){out=std::array<double,1>{doc->GetTime().Get()};return Status::ok;}
            if(!save(scope))return Status::failed;
            out=true;return Status::ok;
        }
        const auto* e=scope.get(r.receiver);
        if(!e)return Status::invalid_receiver;
        if(method==Method::get_name){
            if(r.count)return Status::invalid_arguments;
            const auto name=e->node->GetName();
            std::array<maxon::Char,TextValue::max_size+1> bytes{};
            auto converted=name.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
            if(converted==maxon::FAILED||converted.GetValue()<0||converted.GetValue()>static_cast<maxon::Int>(TextValue::max_size))return Status::invalid_arguments;
            TextValue text{std::string(bytes.data(),static_cast<std::size_t>(converted.GetValue()))};
            if(!native_call::valid_text(text))return Status::invalid_arguments;
            out=std::move(text);return Status::ok;
        }
        if(method==Method::set_name){
            if(r.count!=2||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<bool>(r.arguments[1])||!std::get<bool>(r.arguments[1]))return Status::invalid_arguments;
            const maxon::String name(std::get<TextValue>(r.arguments[0]).value.c_str());
            graphs.invalidate();
            e->node->SetName(name,true);
            if(e->node->GetName()!=name)return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        if(method==Method::get_type){
            if(r.count)return Status::invalid_arguments;
            out=std::array<std::int32_t,1>{e->node->GetType()};return Status::ok;
        }
        if(method==Method::next_material){
            if(!e->material)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return resource(scope,e->material->GetNext(),out);
        }
        auto* object=e->object;
        if(!object)return Status::invalid_receiver;
        if(method==Method::set_pos||method==Method::set_rot||method==Method::set_scale){
            if(r.count!=1||!valid_arg<VectorValue>(r.arguments[0]))return Status::invalid_arguments;
            const auto desired=std::get<VectorValue>(r.arguments[0]);
            for(auto v:desired)if(std::abs(v)>1e7||(method==Method::set_scale&&v<=0))return Status::invalid_arguments;
            graphs.invalidate();
            const Vector v(desired[0],desired[1],desired[2]);
            if(method==Method::set_pos)object->SetRelPos(v);
            else if(method==Method::set_rot)object->SetRelRot(v);
            else object->SetRelScale(v);
            const auto actual=copied(method==Method::set_pos?object->GetRelPos():method==Method::set_rot?object->GetRelRot():object->GetRelScale());
            if(!equal_vector(desired,actual))return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        if(r.count)return Status::invalid_arguments;
        switch(method){
        case Method::down:return resource(scope,object->GetDown(),out);
        case Method::up:return resource(scope,object->GetUp(),out);
        case Method::next_object:return resource(scope,object->GetNext(),out);
        case Method::get_pos:out=copied(object->GetRelPos());return Status::ok;
        case Method::get_rot:out=copied(object->GetRelRot());return Status::ok;
        case Method::get_scale:out=copied(object->GetRelScale());return Status::ok;
        default:return Status::unknown_signature;
        }
    }
};
}
