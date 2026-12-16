#pragma once
#include "omni_cinema_mailbox.h"
#include "omni_generated_scene_bindings.h"
#include "omni_generated_signature_routes.h"
#include "omni_typed_wire.h"
#include "omni_typed_mailbox.h"
#if __has_include("omni_discovery_owner.h")
#include "omni_discovery_owner.h"
#define OMNI_REVIEWED_DISCOVERY_OWNER 1
#endif
#include "omni_generated_scalar_parameters.h"
#include "omni_generated_transaction_policy.h"
#include "omni_undo_journal.h"
#include "omni_scene_sessions.h"
#include "omni_cinema_reflection.h"
#include <string>
#include <bit>
#include <limits>

namespace omni {
// Owner-thread-only traversal; no persistent raw pointers or name supplied by
// a client. IDs are monotonically allocated within a new isolated document.
struct SceneNodes {
    std::array<BaseObject*,ob_scene::scene_limit> nodes{};
    std::array<std::uint32_t,ob_scene::scene_limit> parents{};
    std::size_t count=0;
    bool visit(BaseObject* first,std::uint32_t parent,std::size_t depth) {
        if(depth>16) return false;
        for(auto* p=first;p;p=p->GetNext()) {
            if(count>=nodes.size()) return false;
            std::uint32_t id=0;
            for(std::uint32_t i=1;i<=nodes.size();++i)
                if(p->GetName()==maxon::String("Object ")+maxon::String::IntToString(static_cast<Int32>(i))) { id=i; break; }
            if(!id || nodes[id-1]) return false;
            nodes[id-1]=p;
            parents[id-1]=parent;
            ++count;
            if(p->GetDown() && !visit(p->GetDown(),id,depth+1)) return false;
        }
        return true;
    }
    bool precedes(std::uint32_t seq) const {
        for(std::size_t i=0;i<nodes.size();++i) if(nodes[i] && i+1>=seq) return false;
        return true;
    }
    bool contains(std::uint32_t id) const { return id && id<=nodes.size() && nodes[id-1]; }
    bool in_subtree(std::uint32_t candidate,std::uint32_t ancestor) const {
        for(auto current=candidate;contains(current);current=parents[current-1])
            if(current==ancestor) return true;
        return false;
    }
    std::uint32_t identity(const BaseObject* object) const {
        if(!object) return 0;
        for(std::uint32_t i=1;i<=nodes.size();++i) if(nodes[i-1]==object) return i;
        return 0;
    }
};
inline std::uint32_t scene_kind(BaseObject* p) {
    if(p->GetType()==Onull) return 1;
    if(p->GetType()==Ocube) return 2;
    if(p->GetType()==Osphere) return 3;
    if(p->GetType()==Ocamera) return 4;
    if(p->GetType()==Olight) return 5;
    if(p->GetType()==Oextrude) return 6;
    if(p->GetType()==Opolygon) return 7;
    if(p->GetType()==Ospline) return 8;
    if(p->GetType()==Obend) return 9;
    return 0;
}
struct SceneMaterials {
    std::array<BaseMaterial*,ob_scene::scene_limit> nodes{};
    bool collect(BaseDocument* doc,std::uint32_t seq,const SceneNodes& objects) {
        for(auto* p=doc->GetFirstMaterial();p;p=p->GetNext()) {
            std::uint32_t id=0;
            for(std::uint32_t i=1;i<=nodes.size();++i)
                if(p->GetName()==maxon::String("Material ")+maxon::String::IntToString(static_cast<Int32>(i))) { id=i; break; }
            if(!id || id>=seq || nodes[id-1] || objects.contains(id) || p->GetType()!=Mmaterial) return false;
            nodes[id-1]=p;
        }
        return true;
    }
    BaseMaterial* find(std::uint32_t id) const { return id && id<=nodes.size()?nodes[id-1]:nullptr; }
    std::uint32_t identity(BaseMaterial* material) const {
        if(!material) return 0;
        for(std::uint32_t i=1;i<=nodes.size();++i) if(nodes[i-1]==material) return i;
        return 0;
    }
};
inline bool read_material_color(BaseMaterial* material,std::array<std::uint32_t,3>& actual) {
    GeData value;
    if(!material->GetParameter(ConstDescID(DescLevel(MATERIAL_COLOR_COLOR)),value,DESCFLAGS_GET::NONE) || value.GetType()!=DA_VECTOR) return false;
    const auto c=value.GetVector();
    return encode_scene_vector({0,1000,0,1000},{c.x,c.y,c.z},actual);
}
inline bool write_material_color(BaseMaterial* material,const std::array<std::uint32_t,3>& desired) {
    std::array<double,3> value{};
    if(!decode_scene_vector({0,1000,0,1000},desired,value)) return false;
    if(!material->SetParameter(ConstDescID(DescLevel(MATERIAL_COLOR_COLOR)),GeData(Vector(value[0],value[1],value[2])),DESCFLAGS_SET::NONE)) return false;
    std::array<std::uint32_t,3> actual{};
    return read_material_color(material,actual) && actual==desired;
}
struct SceneTransaction {
    bool active=false;
    UndoJournal<ob_scene::scene_limit> journal;
    bool remember(BaseDocument* doc,BaseList2D* object,std::uint32_t id) {
        if(!active) return true;
        if(!journal.may_change(id)) return false;
        if(!journal.needs_change(id)) return true;
        return doc->AddUndo(UNDOTYPE::CHANGE_NOCHILDREN,object) && journal.record(id,UndoEvent::change);
    }
    bool added(BaseDocument* doc,BaseList2D* node,std::uint32_t id) {
        if(!active) return true;
        return journal.may_create(id) && doc->AddUndo(UNDOTYPE::NEWOBJ,node) && journal.record(id,UndoEvent::create);
    }
    bool removing(BaseDocument* doc,BaseList2D* node,std::uint32_t id) {
        if(!active) return true;
        // A deletion is a distinct lifetime event, even when the object was
        // created or changed earlier in this undo action. The SDK restores
        // the deleted node before replaying its earlier undo records.
        return journal.may_remove(id) && doc->AddUndo(UNDOTYPE::DELETEOBJ,node) && journal.record(id,UndoEvent::remove);
    }
    bool changed() const { return journal.changed(); }
};
// One owner policy interpreter for reviewed native readers.
// The exact signature, receiver family and codec are generated data; no
// operation number is used to choose the SDK method.
inline wire::Response direct_scene_read(BaseDocument* doc,BaseObject* root,const SceneNodes& tree,
    const signature_wire::ReadPolicy& policy,const wire::Request& f,wire::NumericPayload& payload) {
    using wire::Code;
    using namespace signature_wire;
    const auto seq=wire::read_u32(f,4),id=wire::read_u32(f,12);
    auto reply=[&](Code code,std::array<std::uint32_t,3> values={}) {return wire::response(seq,code,values);};
    const auto x=wire::read_u32(f,16);
    const bool container=policy.receiver==ReceiverKind::container_int || policy.receiver==ReceiverKind::container_float;
    const bool time=policy.receiver==ReceiverKind::frame24;
    if((x&&!container&&!time)||wire::read_u32(f,20)||wire::read_u32(f,24)||
       wire::read_u32(f,28)||wire::read_u32(f,32)) return reply(Code::invalid);
    const BaseObject* object=nullptr;
    ob_native::Receivers receiver{static_cast<const BaseObject*>(nullptr)};
    const BaseTime frame(static_cast<Int32>(time && x<=240?x:0),24);
    std::array<omni::native_call::Scalar,2> arguments{};
    std::span<const omni::native_call::Scalar> args{};
    ob_scene::ScalarParameter parameter{};
    if(time) {
        if(id || x>240) return reply(Code::invalid);
        receiver=&frame;
    } else if(policy.receiver==ReceiverKind::document) {
        if(id) return reply(Code::invalid);
        receiver=static_cast<const BaseDocument*>(doc);
    } else {
        if(!id) return reply(Code::invalid);
        if(!tree.contains(id)) return reply(Code::stale);
        auto* node=tree.nodes[id-1];
        object=node;
        const auto kind=scene_kind(node);
        if(policy.kind_mask && (kind>=32 || !(policy.kind_mask&(std::uint32_t{1}<<kind)))) return reply(Code::invalid);
        switch(policy.receiver) {
        case ReceiverKind::object: receiver=object; break;
        case ReceiverKind::point: receiver=static_cast<const PointObject*>(object); break;
        case ReceiverKind::polygon: receiver=static_cast<const PolygonObject*>(object); break;
        case ReceiverKind::container_int:
        case ReceiverKind::container_float: {
            const bool real=policy.receiver==ReceiverKind::container_float;
            if(!ob_scene::scalar_parameter(x,parameter) || object->GetType()!=parameter.kind || parameter.real!=real)
                return reply(Code::invalid);
            const auto* data=object->GetDataInstance();
            if(!data) return reply(Code::uncertain);
            const auto* entry=data->GetDataPointer(parameter.id);
            if(!entry || entry->GetType()!=(real?DA_REAL:DA_LONG)) return reply(Code::invalid);
            receiver=data;
            arguments[0]=static_cast<std::int32_t>(parameter.id);
            if(real) arguments[1]=-1.0;
            else arguments[1]=std::int32_t(-1);
            args=arguments;
            break;
        }
        default: return reply(Code::uncertain);
        }
    }
    if(policy.result==ResultKind::borrowed) {
        if(!object) return reply(Code::uncertain);
        std::uint32_t target_id=0;
        auto resolve=[&](const BaseObject* target,std::uint32_t& scoped) {
            if(target==root) { scoped=0; return true; }
            scoped=tree.identity(target);
            return scoped && scoped!=id;
        };
        if(!ob_native::read_borrowed(policy.signature,object,resolve,target_id)) return reply(Code::uncertain);
        return reply(Code::ok,{target_id,0,0});
    }
    omni::native_call::Result result;
    if(omni::native_call::dispatch(std::span<const ob_native::Route>(ob_native::routes),policy.signature,receiver,args,result)!=omni::native_call::Status::ok)
        return reply(Code::uncertain);
    if(policy.result==ResultKind::integer) {
        const auto* v=std::get_if<std::array<std::int32_t,1>>(&result);
        if(!v || (*v)[0]<policy.minimum || (*v)[0]>policy.maximum || (*v)[0]<0) return reply(Code::uncertain);
        return reply(Code::ok,{static_cast<std::uint32_t>((*v)[0]),0,0});
    }
    if(policy.result==ResultKind::vector) {
        const auto* v=std::get_if<std::array<double,3>>(&result);
        std::array<std::uint32_t,3> encoded{};
        const SceneVectorCodec codec{static_cast<std::uint32_t>(policy.minimum),static_cast<std::uint32_t>(policy.maximum),policy.bias,policy.factor};
        if(!v || !encode_scene_vector(codec,*v,encoded)) return reply(Code::uncertain);
        return reply(Code::ok,encoded);
    }
    if(policy.result==ResultKind::numeric) {
        std::array<double,12> values{};
        if(policy.count==12) {
            const auto* v=std::get_if<std::array<double,12>>(&result);
            if(!v) return reply(Code::uncertain);
            values=*v;
        } else if(policy.count==1) {
            if(const auto* v=std::get_if<std::array<double,1>>(&result)) values[0]=(*v)[0];
            else if(const auto* v=std::get_if<std::array<std::int32_t,1>>(&result)) values[0]=(*v)[0];
            else return reply(Code::uncertain);
        } else return reply(Code::uncertain);
        for(std::size_t i=0;i<policy.count;++i)
            if(!std::isfinite(values[i]) || values[i]<policy.minimum || values[i]>policy.maximum) return reply(Code::uncertain);
        if(container && (values[0]*parameter.factor<parameter.minimum-1e-5 ||
            values[0]*parameter.factor>parameter.maximum+1e-5)) return reply(Code::uncertain);
        static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
        payload.size=policy.count*8;
        for(std::size_t i=0;i<policy.count;++i) {
            const auto bits=std::bit_cast<std::uint64_t>(values[i]);
            for(std::size_t j=0;j<8;++j) payload.bytes[i*8+j]=static_cast<std::uint8_t>(bits>>(8*j));
        }
        return reply(Code::ok,{policy.count,0,0});
    }
    return reply(Code::uncertain);
}
inline native_call::Status invoke_scene_vector_write(BaseDocument* doc,BaseObject* object,
    std::uint32_t id,SceneTransaction& transaction,const signature_wire::WritePolicy& policy,
    const native_call::VectorValue& value,native_call::VectorValue& actual) {
    using native_call::Status;
    const SceneVectorCodec codec{policy.minimum,policy.maximum,policy.bias,policy.factor};
    std::array<std::uint32_t,3> desired{},encoded{};
    native_call::VectorValue normalized{};
    if(!encode_scene_vector(codec,value,desired) || !decode_scene_vector(codec,desired,normalized))
        return Status::invalid_arguments;
    if(!transaction.remember(doc,object,id))return Status::failed;
    if(!ob_native::write(policy.signature,object,normalized) ||
       !ob_native::read<double,3>(policy.readback,static_cast<const BaseObject*>(object),{},actual.data(),3) ||
       !encode_scene_vector(codec,actual,encoded) || encoded!=desired)return Status::failed;
    return Status::ok;
}
inline wire::Response direct_scene_write(BaseDocument* doc,const SceneNodes& tree,
    SceneTransaction& transaction,const signature_wire::WritePolicy& policy,const wire::Request& f) {
    using wire::Code;
    const auto seq=wire::read_u32(f,4),id=wire::read_u32(f,12);
    auto reply=[&](Code code,std::array<std::uint32_t,3> values={}) {return wire::response(seq,code,values);};
    if(!id || wire::read_u32(f,28) || wire::read_u32(f,32)) return reply(Code::invalid);
    if(!tree.contains(id)) return reply(Code::stale);
    auto* object=tree.nodes[id-1];
    const SceneVectorCodec codec{policy.minimum,policy.maximum,policy.bias,policy.factor};
    const std::array<std::uint32_t,3> desired{wire::read_u32(f,16),wire::read_u32(f,20),wire::read_u32(f,24)};
    std::array<double,3> decoded{},actual{};
    std::array<std::uint32_t,3> encoded{};
    if(!decode_scene_vector(codec,desired,decoded)) return reply(Code::invalid);
    if(invoke_scene_vector_write(doc,object,id,transaction,policy,decoded,actual)!=native_call::Status::ok ||
       !encode_scene_vector(codec,actual,encoded)) return reply(Code::uncertain);
    return reply(Code::ok,encoded);
}
inline wire::Response scene_dispatch(BaseDocument* doc,BaseObject* root,const wire::Request& f,SceneTransaction& transaction,wire::NumericPayload& payload,
    const signature_wire::ReadPolicy* direct=nullptr,const signature_wire::WritePolicy* write=nullptr) {
    using wire::Code;
    const auto seq=wire::read_u32(f,4),op=wire::read_u32(f,8),id=wire::read_u32(f,12);
    const auto x=wire::read_u32(f,16),y=wire::read_u32(f,20),z=wire::read_u32(f,24);
    const auto index=wire::read_u32(f,28);
    auto reply=[&](Code code,std::array<std::uint32_t,3> v={}) {return wire::response(seq,code,v);};
    if(!GeIsMainThread() || !doc || !root) return reply(Code::wrong_thread);
    if(wire::read_u32(f,0)!=0x3130424f || !seq || seq>ob_scene::scene_limit || (index && (op<21 || op>24)) || wire::read_u32(f,32)) return reply(Code::malformed);
    SceneNodes tree;
    if(!tree.visit(root->GetDown(),0,0) || !tree.precedes(seq)) return reply(Code::uncertain);
    SceneMaterials materials;
    if(!materials.collect(doc,seq,tree)) return reply(Code::uncertain);
    if(direct && write) return reply(Code::uncertain);
    if(direct) return direct_scene_read(doc,root,tree,*direct,f,payload);
    if(write) return direct_scene_write(doc,tree,transaction,*write,f);
    if(op==33 || op==34 || op==35) {
        if(id||x||y||z||index) return reply(Code::invalid);
        if(op==33) {
            if(transaction.active) return reply(Code::invalid);
            if(!doc->StartUndo()) return reply(Code::uncertain);
            transaction=SceneTransaction{};
            transaction.active=true;
        } else {
            if(!transaction.active) return reply(Code::invalid);
            const bool changed=transaction.changed();
            if(!doc->EndUndo()) return reply(Code::uncertain);
            transaction=SceneTransaction{};
            if(op==35 && changed && !doc->DoUndo()) return reply(Code::uncertain);
        }
        return reply(Code::ok,{1,0,0});
    }
    if(transaction.active && !ob_scene::transaction_allows(op)) return reply(Code::invalid);
    if(op==53) {
        if(id||x||y||z||index) return reply(Code::invalid);
        const auto status=verify_reflected_purity_member();
        if(status==ReflectionInvokeStatus::unavailable) return reply(Code::invalid);
        if(status!=ReflectionInvokeStatus::ok) return reply(Code::uncertain);
        return reply(Code::ok,{1,0,0});
    }
    if(op==10) {
        if(id||x||y||z) return reply(Code::invalid);
        return reply(Code::ok,{static_cast<std::uint32_t>(tree.count),0,0});
    }
    if(op==26) {
        if(id || x>1000 || y>1000 || z>1000) return reply(Code::invalid);
        auto owned=ob_owned::allocate_material(Mmaterial);
        auto* material=owned.get();
        if(!material) return reply(Code::invalid);
        if(!write_material_color(material,{x,y,z})) return reply(Code::invalid);
        material->SetName(maxon::String("Material ")+maxon::String::IntToString(static_cast<Int32>(seq)));
        const auto transferred=transfer_to_host(owned,[&](BaseMaterial* p){doc->InsertMaterial(p);},
            [&](BaseMaterial* p){
                SceneMaterials after;
                return after.collect(doc,seq+1,tree) && after.find(seq)==p;
            });
        if(transferred!=TransferStatus::verified || !transaction.added(doc,material,seq))
            return reply(Code::uncertain);
        return reply(Code::ok,{seq,0,0});
    }
    if(op==49) {
        if(!id || x || y || z || index) return reply(Code::invalid);
        auto* material=materials.find(id);
        if(!material) return reply(Code::stale);
        // The isolated reviewed object/tag domain is managed. A material
        // may be deleted after its last reference is detached, even inside
        // the same transaction; the reference check always precedes mutation.
        if(transaction.active && !transaction.journal.may_remove(id)) return reply(Code::invalid);
        for(auto* node:tree.nodes) if(node) {
            for(auto* tag=node->GetFirstTag();tag;tag=tag->GetNext()) {
                if(tag->GetType()==Ttexture && static_cast<TextureTag*>(tag)->GetMaterial()==material)
                    return reply(Code::invalid);
            }
        }
        if(!transaction.removing(doc,material,id)) return reply(Code::uncertain);
        material->Remove();
        BaseMaterial::Free(material);
        SceneMaterials after;
        if(!after.collect(doc,seq,tree) || after.find(id)) return reply(Code::uncertain);
        for(std::uint32_t i=1;i<=materials.nodes.size();++i)
            if(i!=id && after.find(i)!=materials.find(i)) return reply(Code::uncertain);
        return reply(Code::ok,{id,0,0});
    }
    if(op==27 || op==28) {
        auto* material=materials.find(id);
        if(!material) return reply(Code::stale);
        if(op==27) {
            if(x>1000 || y>1000 || z>1000) return reply(Code::invalid);
            if(!transaction.remember(doc,material,id)) return reply(Code::uncertain);
            if(!write_material_color(material,{x,y,z})) return reply(Code::uncertain);
        } else if(x||y||z) return reply(Code::invalid);
        std::array<std::uint32_t,3> actual{};
        if(!read_material_color(material,actual)) return reply(Code::uncertain);
        return reply(Code::ok,actual);
    }
    if(op==4 || op==19 || op==20) {
        const auto kind=op==4?id:op==19?7u:8u;
        const auto parent_id=op==4?x:id;
        if(tree.count==tree.nodes.size() || z ||
           (op==4 && ((kind<1 || (kind>6 && kind!=9)) || y)) ||
           (op==19 && (x<3 || x>16 || y<1 || y>x-2)) ||
           (op==20 && (x<2 || x>16 || y))) return reply(Code::invalid);
        if(parent_id && !tree.contains(parent_id)) return reply(Code::stale);
        auto* parent=parent_id?tree.nodes[parent_id-1]:root;
        std::size_t depth=0;
        for(auto* p=parent;p && p!=root;p=p->GetUp()) if(++depth>=15) return reply(Code::invalid);
        ob_owned::OwnedBaseObject owned;
        BaseObject* object=nullptr;
        if(op==4) {
            const Int32 types[]={Onull,Ocube,Osphere,Ocamera,Olight,Oextrude};
            owned=ob_owned::allocate_primitive(kind==9?Obend:types[kind-1]);
            object=owned.get();
        } else {
            PointObject* points=nullptr;
            if(op==19) {
                owned=ob_owned::allocate_mesh(static_cast<Int32>(x),static_cast<Int32>(y));
                auto* mesh=static_cast<PolygonObject*>(owned.get());
                if(!mesh) return reply(Code::invalid);
                object=mesh;
                auto* polygons=mesh->GetPolygonW();
                if(!polygons) return reply(Code::invalid);
                for(std::uint32_t j=0;j<y;++j) polygons[j]=CPolygon(0,static_cast<Int32>(j+1),static_cast<Int32>(j+2),static_cast<Int32>(j+2));
                points=mesh;
            } else {
                owned=ob_owned::allocate_spline(static_cast<Int32>(x),SPLINETYPE::LINEAR);
                points=static_cast<SplineObject*>(owned.get());
                object=points;
            }
            if(!object) return reply(Code::invalid);
            auto* coordinates=points->GetPointW();
            if(!coordinates) return reply(Code::invalid);
            for(std::uint32_t j=0;j<x;++j) coordinates[j]=Vector(10*j,j*j,0);
            object->Message(MSG_UPDATE);
        }
        if(!object) return reply(Code::invalid);
        const auto next=seq;
        object->SetName(maxon::String("Object ")+maxon::String::IntToString(static_cast<Int32>(next)));
        auto* last=parent->GetDown();
        while(last && last->GetNext()) last=last->GetNext();
        const auto transferred=transfer_to_host(owned,[&](BaseObject* p){doc->InsertObject(p,parent,last);},
            [&](BaseObject* p){
                SceneNodes after;SceneMaterials checked;
                return p->GetUp()==parent && scene_kind(p)==kind && after.visit(root->GetDown(),0,0) &&
                    after.precedes(seq+1) && after.identity(p)==seq && checked.collect(doc,seq+1,after);
            });
        if(transferred!=TransferStatus::verified || !transaction.added(doc,object,seq))
            return reply(Code::uncertain);
        return reply(Code::ok,{next,kind,parent_id});
    }
    if(op==48) {
        if(!id || x || y || z || index) return reply(Code::invalid);
        if(!tree.contains(id)) return reply(Code::stale);
        auto* object=tree.nodes[id-1];
        const auto kind=scene_kind(object);
        if(!kind) return reply(Code::uncertain);
        std::uint32_t available=0,writable=0;
        static_assert(ob_scene::description_selector_limit<=32);
        for(std::uint32_t selector=1;selector<=ob_scene::description_selector_limit;++selector) {
            ob_scene::DescriptionParameter p{};
            if(!ob_scene::description_parameter(selector,p) || object->GetType()!=p.kind) continue;
            DescID parameter;
            bool editable=false;
            const auto status=reviewed_description(object,p.path,p.depth,parameter,editable);
            if(status==ReviewedDescriptionStatus::uncertain) return reply(Code::uncertain);
            if(status!=ReviewedDescriptionStatus::found) continue;
            const auto bit=std::uint32_t{1}<<(selector-1);
            available|=bit;
            if(editable) writable|=bit;
        }
        return reply(Code::ok,{kind,available,writable});
    }
    if(ob_scene::resource_operation(op)) {
        if(!id || x || y || z || index) return reply(Code::invalid);
        if(!tree.contains(id)) return reply(Code::stale);
        const auto getter=ob_scene::resource_getter(op);
        if(getter.empty()) return reply(Code::uncertain);
        const auto* object=tree.nodes[id-1];
        std::uint32_t target_id=0;
        auto resolve=[&](const BaseObject* target,std::uint32_t& scoped) {
            if(target==root) { scoped=0; return true; }
            scoped=tree.identity(target);
            return scoped && scoped!=id;
        };
        if(!ob_native::read_borrowed(getter,object,resolve,target_id)) return reply(Code::uncertain);
        return reply(Code::ok,{target_id,0,0});
    }
    if(ob_scene::numeric_operation(op)) {
        if(y||z||index) return reply(Code::invalid);
        const auto* object=tree.contains(id)?tree.nodes[id-1]:nullptr;
        std::array<double,12> values{};
        std::uint32_t count=0;
        switch(ob_scene::numeric_read(op,object,id,x,values,count)) {
        case ob_scene::ScalarReadStatus::ok: break;
        case ob_scene::ScalarReadStatus::stale: return reply(Code::stale);
        case ob_scene::ScalarReadStatus::invalid: return reply(Code::invalid);
        default: return reply(Code::uncertain);
        }
        static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
        if(!count || count>values.size()) return reply(Code::uncertain);
        payload.size=static_cast<std::size_t>(count)*8;
        for(std::size_t i=0;i<count;++i) {
            const auto bits=std::bit_cast<std::uint64_t>(values[i]);
            for(std::size_t j=0;j<8;++j) payload.bytes[i*8+j]=static_cast<std::uint8_t>(bits>>(8*j));
        }
        return reply(Code::ok,{count,0,0});
    }
    if(ob_scene::scalar_operation(op)) {
        if(x||y||z||index) return reply(Code::invalid);
        const auto* object=tree.contains(id)?tree.nodes[id-1]:nullptr;
        std::uint32_t value=0;
        switch(ob_scene::scalar_read(op,doc,object,object?scene_kind(tree.nodes[id-1]):0,id,value)) {
        case ob_scene::ScalarReadStatus::ok: return reply(Code::ok,{value,0,0});
        case ob_scene::ScalarReadStatus::stale: return reply(Code::stale);
        case ob_scene::ScalarReadStatus::invalid: return reply(Code::invalid);
        default: return reply(Code::uncertain);
        }
    }
    SceneVectorCodec codec{};
    const bool vector_operation=ob_scene::codec(op,codec);
    if(!vector_operation && op!=7 && op!=8 && op!=9 && op!=16 && op!=17 && op!=18 && (op<21 || op>24) && op!=29 && op!=30 && op!=31 && op!=32 && op!=36 && op!=50 && op!=51 && op!=52) return reply(Code::invalid);
    if(!tree.contains(id)) return reply(Code::stale);
    auto* object=tree.nodes[id-1];
    if(op==36) {
        if(object->GetType()!=Ocamera || x<64 || x>256 || y<64 || y>256 || z) return reply(Code::invalid);
        // Host owner renders only after this native camera and bounds check.
        return reply(Code::ok,{x,y,1});
    }
    if(op==31 || op==32) {
        if(x!=1 || object->GetType()!=Osphere || y>240 || (op==31 && (z<1 || z>10000)) || (op==32 && z)) return reply(Code::invalid);
        const DescID parameter=DescID::Create(DescLevel(PRIM_SPHERE_RAD,DTYPE_REAL,0));
        const BaseTime time(static_cast<Int32>(y),24);
        if(op==31 && !transaction.remember(doc,object,id)) return reply(Code::uncertain);
        auto* track=object->FindCTrack(parameter);
        if(!track) {
            if(op==32) return reply(Code::stale);
            track=CTrack::Alloc(object,parameter);
            if(!track) return reply(Code::invalid);
            object->InsertTrackSorted(track);
        }
        auto* curve=track->GetCurve();
        if(!curve) return reply(Code::uncertain);
        Int32 key_index=-1;
        const auto* found=curve->FindKey(time,&key_index,FINDANIM::EXACT);
        if(op==31) {
            auto* key=found?curve->GetKey(key_index):curve->AddKey(time);
            if(!key) return reply(Code::uncertain);
            key->SetValue(curve,static_cast<Float>(z));
            found=curve->FindKey(time,nullptr,FINDANIM::EXACT);
            if(!found) return reply(Code::uncertain);
        } else if(!found) return reply(Code::stale);
        const double actual=found->GetValue();
        if(!std::isfinite(actual) || actual<1 || actual>10000 || std::floor(actual)!=actual || (op==31 && actual!=z)) return reply(Code::uncertain);
        return reply(Code::ok,{x,y,static_cast<std::uint32_t>(actual)});
    }
    if(op==29 || op==30 || op==50) {
        const auto kind=scene_kind(object);
        if(kind!=2 && kind!=3 && kind!=7) return reply(Code::invalid);
        auto* tag=static_cast<TextureTag*>(object->GetTag(Ttexture));
        if(op==50) {
            if(!x || y || z) return reply(Code::invalid);
            auto* expected=materials.find(x);
            if(!expected) return reply(Code::stale);
            if(!tag || tag->GetMaterial()!=expected) return reply(Code::invalid);
            // Undo the tag deletion via the existing object change record.
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            tag->Remove();
            BaseTag* removed_tag=tag;
            BaseTag::Free(removed_tag);
            if(object->GetTag(Ttexture)) return reply(Code::uncertain);
            return reply(Code::ok,{x,0,0});
        }
        if(op==29) {
            if(y||z) return reply(Code::invalid);
            auto* material=materials.find(x);
            if(!material) return reply(Code::stale);
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            if(!tag) {
                auto owned=ob_owned::allocate_texture_tag();
                tag=static_cast<TextureTag*>(owned.get());
                if(!tag) return reply(Code::invalid);
                tag->SetMaterial(material);
                const auto transferred=transfer_to_host(owned,[&](BaseTag* p){object->InsertTag(p);},
                    [&](BaseTag* p){return object->GetTag(Ttexture)==p && tag->GetMaterial()==material;});
                if(transferred!=TransferStatus::verified)return reply(Code::uncertain);
            } else tag->SetMaterial(material);
            if(tag->GetMaterial()!=material || object->GetTag(Ttexture)!=tag) return reply(Code::uncertain);
        } else if(x||y||z) return reply(Code::invalid);
        if(!tag) return reply(Code::invalid);
        const auto actual=materials.identity(tag->GetMaterial());
        if(!actual || (op==29 && actual!=x)) return reply(Code::uncertain);
        return reply(Code::ok,{actual,0,0});
    }
    if(op>=21 && op<=24) {
        const auto kind=scene_kind(object);
        if(kind!=7 && kind!=8) return reply(Code::invalid);
        auto* points=static_cast<PointObject*>(object);
        const auto count=points->GetPointCount();
        if(count<2 || count>16) return reply(Code::uncertain);
        auto* mesh=kind==7?static_cast<PolygonObject*>(object):nullptr;
        const auto faces=mesh?mesh->GetPolygonCount():0;
        if(faces<0 || faces>count-2) return reply(Code::uncertain);
        if(op==21 || op==22) {
            if(index>=static_cast<std::uint32_t>(count)) return reply(Code::invalid);
            const SceneVectorCodec position_codec{0,20000,10000,1};
            const std::array<std::uint32_t,3> desired{x,y,z};
            if(op==21) {
                std::array<double,3> value{};
                if(!decode_scene_vector(position_codec,desired,value)) return reply(Code::invalid);
                if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
                auto* write=points->GetPointW();
                if(!write) return reply(Code::uncertain);
                write[index]=Vector(value[0],value[1],value[2]);
                points->Message(MSG_UPDATE);
            } else if(x||y||z) return reply(Code::invalid);
            const auto* read=points->GetPointR();
            if(!read) return reply(Code::uncertain);
            const auto& p=read[index];
            std::array<std::uint32_t,3> actual{};
            if(!encode_scene_vector(position_codec,{p.x,p.y,p.z},actual) || (op==21 && actual!=desired)) return reply(Code::uncertain);
            return reply(Code::ok,actual);
        }
        if(!mesh || index>=static_cast<std::uint32_t>(faces)) return reply(Code::invalid);
        const auto valid=[&](std::uint32_t a,std::uint32_t b,std::uint32_t c) {
            return a<static_cast<std::uint32_t>(count) && b<static_cast<std::uint32_t>(count) &&
                   c<static_cast<std::uint32_t>(count) && a!=b && a!=c && b!=c;
        };
        if(op==23) {
            if(!valid(x,y,z)) return reply(Code::invalid);
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            auto* write=mesh->GetPolygonW();
            if(!write) return reply(Code::uncertain);
            write[index]=CPolygon(static_cast<Int32>(x),static_cast<Int32>(y),static_cast<Int32>(z),static_cast<Int32>(z));
            mesh->Message(MSG_UPDATE);
        } else if(x||y||z) return reply(Code::invalid);
        const auto* read=mesh->GetPolygonR();
        if(!read) return reply(Code::uncertain);
        const auto& p=read[index];
        const std::array<std::uint32_t,3> actual{static_cast<std::uint32_t>(p.a),static_cast<std::uint32_t>(p.b),static_cast<std::uint32_t>(p.c)};
        if(p.c!=p.d || !valid(actual[0],actual[1],actual[2]) || (op==23 && actual!=std::array<std::uint32_t,3>{x,y,z})) return reply(Code::uncertain);
        return reply(Code::ok,actual);
    }
    if(op==51 || op==52) {
        ob_scene::DescriptionParameter p{};
        if(!ob_scene::description_parameter(x,p) || object->GetType()!=p.kind || !p.depth ||
           p.path[p.depth-1].dtype!=DTYPE_BOOL || z || y>1 || (op==52 && y)) return reply(Code::invalid);
        DescID parameter;
        bool editable=false;
        const auto found=reviewed_description(object,p.path,p.depth,parameter,editable);
        if(found==ReviewedDescriptionStatus::uncertain) return reply(Code::uncertain);
        if(found!=ReviewedDescriptionStatus::found || (op==51 && !editable)) return reply(Code::invalid);
        GeData value;
        if(!object->GetParameter(parameter,value,DESCFLAGS_GET::NONE) || value.GetType()!=DA_LONG ||
           (value.GetInt32()!=0 && value.GetInt32()!=1)) return reply(Code::invalid);
        if(op==51) {
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            if(!object->SetParameter(parameter,GeData(static_cast<Int32>(y)),DESCFLAGS_SET::NONE)) return reply(Code::uncertain);
        }
        if(!object->GetParameter(parameter,value,DESCFLAGS_GET::NONE) || value.GetType()!=DA_LONG ||
           (value.GetInt32()!=0 && value.GetInt32()!=1)) return reply(Code::uncertain);
        const auto actual=static_cast<std::uint32_t>(value.GetInt32());
        if(op==51 && actual!=y) return reply(Code::uncertain);
        return reply(Code::ok,{x,actual,0});
    }
    if(op==17 || op==18) {
        ob_scene::ScalarParameter p{};
        if(!ob_scene::scalar_parameter(x,p) || object->GetType()!=p.kind || z ||
           (op==17 && (y<p.minimum || y>p.maximum)) || (op==18 && y)) return reply(Code::invalid);
        DescID parameter;
        bool editable=false;
        ob_scene::DescriptionParameter description{};
        if(!ob_scene::description_parameter(x,description) || description.kind!=p.kind) return reply(Code::uncertain);
        const auto found=reviewed_description(object,description.path,description.depth,parameter,editable);
        if(found==ReviewedDescriptionStatus::uncertain) return reply(Code::uncertain);
        if(found!=ReviewedDescriptionStatus::found || (op==17 && !editable)) return reply(Code::invalid);
        GeData before;
        if(!object->GetParameter(parameter,before,DESCFLAGS_GET::NONE) ||
           before.GetType()!=(p.real?DA_REAL:DA_LONG)) return reply(Code::invalid);
        if(op==17) {
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            const GeData desired=p.real?GeData(static_cast<Float>(y)/static_cast<Float>(p.factor)):GeData(static_cast<Int32>(y));
            if(!object->SetParameter(parameter,desired,DESCFLAGS_SET::NONE)) return reply(Code::uncertain);
        }
        GeData value;
        if(!object->GetParameter(parameter,value,DESCFLAGS_GET::NONE) ||
           value.GetType()!=(p.real?DA_REAL:DA_LONG)) return reply(Code::uncertain);
        const double actual=(p.real?static_cast<double>(value.GetFloat()):static_cast<double>(value.GetInt32()))*p.factor;
        if(!std::isfinite(actual)) return reply(Code::uncertain);
        const double rounded=std::round(actual);
        if(rounded<p.minimum || rounded>p.maximum || std::fabs(actual-rounded)>1e-5) return reply(Code::uncertain);
        const auto encoded=static_cast<std::uint32_t>(rounded);
        if(op==17 && encoded!=y) return reply(Code::uncertain);
        return reply(Code::ok,{x,encoded,0});
    }
    if(op==16) {
        if(!x || x>ob_scene::scene_limit || y || z) return reply(Code::invalid);
        std::array<bool,ob_scene::scene_limit> removed{};
        std::size_t count=0;
        for(std::uint32_t i=1;i<=tree.nodes.size();++i) {
            if(!tree.in_subtree(i,id)) continue;
            // Preflight every identity before mutation. CHANGE/NEWOBJ and
            // DELETEOBJ are separately recorded, in SDK undo order.
            if(transaction.active && !transaction.journal.may_remove(i)) return reply(Code::invalid);
            removed[i-1]=true;
            ++count;
        }
        if(count!=x) return reply(Code::invalid);
        // Child-first deletion makes every DELETEOBJ record a leaf record.
        // Undo reverses the order, restoring parents before their children.
        for(std::size_t remaining=count;remaining>0;--remaining) {
            std::uint32_t leaf=0;
            for(std::uint32_t i=1;i<=tree.nodes.size();++i) {
                if(!removed[i-1] || !tree.nodes[i-1]) continue;
                if(!tree.nodes[i-1]->GetDown()) { leaf=i; break; }
            }
            if(!leaf) return reply(Code::uncertain);
            auto* node=tree.nodes[leaf-1];
            if(!transaction.removing(doc,node,leaf)) return reply(Code::uncertain);
            node->Remove();
            BaseObject::Free(node);
            tree.nodes[leaf-1]=nullptr;
        }
        SceneNodes after;
        if(!after.visit(root->GetDown(),0,0) || !after.precedes(seq) ||
           after.count+count!=tree.count) return reply(Code::uncertain);
        for(std::uint32_t i=1;i<=tree.nodes.size();++i) {
            if(removed[i-1]) {
                if(after.contains(i)) return reply(Code::uncertain);
            } else if(after.nodes[i-1]!=tree.nodes[i-1] ||
                      after.parents[i-1]!=tree.parents[i-1]) return reply(Code::uncertain);
        }
        return reply(Code::ok,{id,static_cast<std::uint32_t>(count),0});
    }
    if(op==9) {
        if(x||y||z) return reply(Code::invalid);
        return reply(Code::ok,{id,scene_kind(object),tree.parents[id-1]});
    }
    if(vector_operation) {
        auto setter=ob_scene::setter(op);
        const std::array<std::uint32_t,3> desired{x,y,z};
        if(!setter.empty()) {
            std::array<double,3> decoded{};
            if(!decode_scene_vector(codec,desired,decoded)) return reply(Code::invalid);
            if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
            if(!ob_native::write(setter,object,decoded)) return reply(Code::uncertain);
        } else if(x||y||z) return reply(Code::invalid);
        std::array<double,3> value{};
        std::array<std::uint32_t,3> actual{};
        if(!ob_scene::readback(op,object,value.data()) || !encode_scene_vector(codec,value,actual)) return reply(Code::uncertain);
        if(!setter.empty() && actual!=desired) return reply(Code::uncertain);
        return reply(Code::ok,actual);
    }
    if(object->GetType()!=Ocube) return reply(Code::invalid);
    DescID parameter;
    bool editable=false;
    ob_scene::DescriptionParameter description{};
    if(!ob_scene::description_parameter(7,description) || description.kind!=Ocube) return reply(Code::uncertain);
    const auto found=reviewed_description(object,description.path,description.depth,parameter,editable);
    if(found==ReviewedDescriptionStatus::uncertain) return reply(Code::uncertain);
    if(found!=ReviewedDescriptionStatus::found || (op==7 && !editable)) return reply(Code::invalid);
    GeData before;
    if(!object->GetParameter(parameter,before,DESCFLAGS_GET::NONE) || before.GetType()!=DA_VECTOR)
        return reply(Code::invalid);
    std::array<std::uint32_t,3> before_vector{},before_components{};
    if(!wire::dimensions(convert_value(before),before_vector) ||
       !reviewed_vector_components(object,parameter,before_components) ||
       before_components!=before_vector) return reply(Code::invalid);
    if(op==7) {
        if(x<1||x>10000||y<1||y>10000||z<1||z>10000) return reply(Code::invalid);
        if(!transaction.remember(doc,object,id)) return reply(Code::uncertain);
        if(!object->SetParameter(parameter,GeData(Vector(x,y,z)),DESCFLAGS_SET::NONE)) return reply(Code::uncertain);
    } else if(x||y||z) return reply(Code::invalid);
    GeData value;
    std::array<std::uint32_t,3> actual{};
    if(!object->GetParameter(parameter,value,DESCFLAGS_GET::NONE) || !wire::dimensions(convert_value(value),actual)) return reply(Code::uncertain);
    std::array<std::uint32_t,3> components{};
    if(!reviewed_vector_components(object,parameter,components) || components!=actual)
        return reply(Code::uncertain);
    if(op==7 && actual!=std::array<std::uint32_t,3>{x,y,z}) return reply(Code::uncertain);
    return reply(Code::ok,actual);
}
// OB03 uses the same reviewed managed owner context as OB02. Initial
// support is restricted to object value readers, not borrowed resources,
// contextual receivers, writes or unreviewed discovery exports.
// A generated receiver variant contains only SDK classes that were actually
// compiled. This helper makes an absent alternative a rejected receiver,
// not a requirement to add dummy alternatives to every generated build.
template<class Variant,class Pointer>
bool assign_discovered_receiver(Variant& receiver,Pointer pointer){
    if(!pointer)return false;
    if constexpr([]<class... T>(std::variant<T...>*){return (std::is_same_v<Pointer,T>||...);}(static_cast<Variant*>(nullptr))){receiver=pointer;return true;}
    else return false;
}
inline native_call::Status typed_scene_read(BaseDocument* doc,BaseObject* root,
    const typed_wire::Request& request,native_call::Result& result) {
    using native_call::Status;
    using namespace signature_wire;
    if(!GeIsMainThread() || !doc || !root) return Status::failed;
    const auto* policy=read_policy(direct_reads,request.identity().substr(3));
    if(!policy) {
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        const auto* review=discovery_owner::find(ob_discovered::policies,request.identity());
        if(!review)return Status::unknown_signature;
        SceneNodes tree;SceneMaterials materials;
        if(!tree.visit(root->GetDown(),0,0) || !tree.precedes(request.sequence) ||
           !materials.collect(doc,request.sequence,tree))return Status::failed;
        auto* object=tree.contains(request.receiver)?tree.nodes[request.receiver-1]:nullptr;
        auto* material=materials.find(request.receiver);
        if(!object&&!material)return Status::invalid_receiver;
        const auto kind=object?scene_kind(object):0;
        if(object&&!kind)return Status::invalid_receiver;
        using discovery_owner::Receiver;
        std::int32_t points=0;
        std::int32_t polygons=0;
        auto select=[&](auto& receiver){
            switch(review->receiver){
                case Receiver::object:return assign_discovered_receiver(receiver,static_cast<const BaseObject*>(object));
                case Receiver::point:{
                    if(kind!=7&&kind!=8)return false;
                    const auto* node=static_cast<const PointObject*>(object);
                    points=node->GetPointCount();
                    return assign_discovered_receiver(receiver,node);
                }
                case Receiver::polygon:{
                    if(kind!=7)return false;
                    const auto* node=static_cast<const PolygonObject*>(object);
                    points=node->GetPointCount();polygons=node->GetPolygonCount();
                    return assign_discovered_receiver(receiver,node);
                }
                case Receiver::material:return assign_discovered_receiver(receiver,static_cast<const BaseMaterial*>(material));
                case Receiver::list_node:return assign_discovered_receiver(receiver,object?static_cast<const BaseList2D*>(object):static_cast<const BaseList2D*>(material));
            }
            return false;
        };
        const auto args=std::span<const native_call::Scalar>(request.arguments.data(),request.count);
        Status status=Status::failed;
        if(review->value==discovery_owner::Value::resource) {
            ob_discovered_borrowed::Receivers borrowed{};
            if(!select(borrowed))return Status::invalid_receiver;
            if(!discovery_owner::arguments(*review,request,points,polygons))return Status::invalid_arguments;
            auto resolve=[&](const BaseList2D* pointer,native_call::ResourceValue& out){
                SceneNodes live;
                SceneMaterials live_materials;
                if(!live.visit(root->GetDown(),0,0)||!live.precedes(request.sequence)||
                   !live_materials.collect(doc,request.sequence,live))return false;
                // The pointer is only a comparison token. Resolve to a stable
                // ID shared by the managed object and material namespaces.
                for(std::uint32_t id=1;id<=live.nodes.size();++id){
                    if(live.contains(id)&&static_cast<const BaseList2D*>(live.nodes[id-1])==pointer&&
                       tree.contains(id)&&tree.nodes[id-1]==live.nodes[id-1]){
                        out.id=id;return true;
                    }
                    auto* item=live_materials.find(id);
                    if(item&&static_cast<const BaseList2D*>(item)==pointer&&materials.find(id)==item){
                        out.id=id;return true;
                    }
                }
                return false;
            };
            status=ob_discovered_borrowed::invoke(request.identity(),borrowed,args,resolve,result);
        } else {
            ob_discovered::Receivers receiver{};
            if(!select(receiver))return Status::invalid_receiver;
            if(!discovery_owner::arguments(*review,request,points,polygons))return Status::invalid_arguments;
            status=ob_discovered::invoke(request.identity(),receiver,args,result);
        }
        if(status!=Status::ok || !discovery_owner::result(*review,result))return Status::failed;
        return Status::ok;
#else
        return Status::unknown_signature;
#endif
    }
    const bool container=policy->receiver==ReceiverKind::container_int || policy->receiver==ReceiverKind::container_float;
    if(request.count!=(container?1u:0u) || (!container && policy->receiver!=ReceiverKind::object &&
       policy->receiver!=ReceiverKind::point && policy->receiver!=ReceiverKind::polygon) ||
       policy->result==ResultKind::borrowed) return Status::invalid_arguments;
    SceneNodes tree;
    SceneMaterials materials;
    if(!tree.visit(root->GetDown(),0,0) || !tree.precedes(request.sequence) ||
       !materials.collect(doc,request.sequence,tree)) return Status::failed;
    if(!tree.contains(request.receiver)) return Status::invalid_receiver;
    auto* object=tree.nodes[request.receiver-1];
    const auto kind=scene_kind(object);
    if(!kind || (policy->kind_mask && (kind>=32 || !(policy->kind_mask&(std::uint32_t{1}<<kind)))))
        return Status::invalid_arguments;
    ob_native::Receivers receiver{static_cast<const BaseObject*>(object)};
    if(policy->receiver==ReceiverKind::point) receiver=static_cast<const PointObject*>(object);
    if(policy->receiver==ReceiverKind::polygon) receiver=static_cast<const PolygonObject*>(object);
    std::array<native_call::Scalar,2> arguments{};
    std::span<const native_call::Scalar> args{};
    ob_scene::ScalarParameter parameter{};
    if(container) {
        const auto* selector=std::get_if<std::int32_t>(&request.arguments[0]);
        const bool real=policy->receiver==ReceiverKind::container_float;
        if(!selector || *selector<=0 || !ob_scene::scalar_parameter(static_cast<std::uint32_t>(*selector),parameter) ||
           object->GetType()!=parameter.kind || parameter.real!=real) return Status::invalid_arguments;
        const auto* data=object->GetDataInstance();
        if(!data)return Status::failed;
        const auto* entry=data->GetDataPointer(parameter.id);
        if(!entry || entry->GetType()!=(real?DA_REAL:DA_LONG))return Status::invalid_arguments;
        receiver=data;arguments[0]=static_cast<std::int32_t>(parameter.id);
        if(real)arguments[1]=-1.0;else arguments[1]=std::int32_t(-1);
        args=arguments;
    }
    const auto status=native_call::dispatch(std::span<const ob_native::Route>(ob_native::routes),
        policy->signature,receiver,args,result);
    if(status!=Status::ok) return Status::failed;
    if(policy->result==ResultKind::integer) {
        const auto* v=std::get_if<std::array<std::int32_t,1>>(&result);
        if(!v || (*v)[0]<policy->minimum || (*v)[0]>policy->maximum) return Status::failed;
    } else if(policy->result==ResultKind::vector) {
        const auto* v=std::get_if<std::array<double,3>>(&result);
        std::array<std::uint32_t,3> encoded{};
        const SceneVectorCodec codec{static_cast<std::uint32_t>(policy->minimum),
            static_cast<std::uint32_t>(policy->maximum),policy->bias,policy->factor};
        if(!v || !encode_scene_vector(codec,*v,encoded)) return Status::failed;
    } else if(policy->result==ResultKind::numeric) {
        if(container) {
            double value=0;
            if(policy->receiver==ReceiverKind::container_float) {
                const auto* v=std::get_if<std::array<double,1>>(&result);
                if(!v)return Status::failed;
                value=(*v)[0];
            } else {
                const auto* v=std::get_if<std::array<std::int32_t,1>>(&result);
                if(!v)return Status::failed;
                value=(*v)[0];
            }
            if(!std::isfinite(value) || value<policy->minimum || value>policy->maximum ||
               value*parameter.factor<parameter.minimum-1e-5 || value*parameter.factor>parameter.maximum+1e-5)
                return Status::failed;
        } else {
            const auto* v=std::get_if<std::array<double,12>>(&result);
            if(!v || policy->count!=v->size()) return Status::failed;
            for(auto x:*v) if(!std::isfinite(x) || x<policy->minimum || x>policy->maximum) return Status::failed;
        }
    } else return Status::failed;
    return Status::ok;
}
inline native_call::Status typed_scene_write(BaseDocument* doc,BaseObject* root,
    SceneTransaction& transaction,const signature_wire::WritePolicy& policy,
    const typed_wire::Request& request,native_call::Result& result) {
    using native_call::Status;
    if(!GeIsMainThread() || !doc || !root)return Status::failed;
    if(request.count!=1)return Status::invalid_arguments;
    const auto* value=std::get_if<native_call::VectorValue>(&request.arguments[0]);
    if(!value)return Status::invalid_arguments;
    SceneNodes tree;SceneMaterials materials;
    if(!tree.visit(root->GetDown(),0,0) || !tree.precedes(request.sequence) ||
       !materials.collect(doc,request.sequence,tree))return Status::failed;
    if(!tree.contains(request.receiver))return Status::invalid_receiver;
    native_call::VectorValue actual{};
    auto status=invoke_scene_vector_write(doc,tree.nodes[request.receiver-1],request.receiver,
        transaction,policy,*value,actual);
    if(status==Status::ok)result=actual;
    return status;
}
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
// Standalone nonstructural mutations are admitted only for an isolated,
// static, tagless leaf. A local semantic review must establish that the
// setter does not overlap managed state or change topology.
inline native_call::Status typed_discovery_write(BaseDocument* doc,BaseObject* root,
    SceneTransaction& transaction,const discovery_owner::MutationPolicy& policy,
    const typed_wire::Request& request,native_call::Result& result) {
    using native_call::Status;
    if(!GeIsMainThread() || !doc || !root || transaction.active)return Status::invalid_arguments;
    native_call::Result wanted;
    if(!discovery_owner::desired(policy,request,wanted))return Status::invalid_arguments;
    SceneNodes tree;SceneMaterials materials;
    if(!tree.visit(root->GetDown(),0,0) || !tree.precedes(request.sequence) ||
       !materials.collect(doc,request.sequence,tree))return Status::failed;
    if(!tree.contains(request.receiver))return Status::invalid_receiver;
    auto* object=tree.nodes[request.receiver-1];
    if(!scene_kind(object) || object->GetDown() || object->GetFirstTag() || object->GetFirstCTrack())
        return Status::invalid_arguments;
    ob_discovered::Receivers reader{static_cast<const BaseObject*>(object)};
    ob_discovered_mutation::Receivers writer{object};
    native_call::Result before;
    if(ob_discovered::invoke(policy.readback,reader,{},before)!=Status::ok ||
       !discovery_owner::matches(policy,before,before))return Status::failed;
    if(!doc->StartUndo())return Status::failed;
    if(!doc->AddUndo(UNDOTYPE::CHANGE_NOCHILDREN,object)) {
        doc->EndUndo();return Status::failed;
    }
    const auto status=ob_discovered_mutation::invoke(request.identity(),writer,
        std::span<const native_call::Scalar>(request.arguments.data(),request.count));
    SceneNodes after;SceneMaterials after_materials;
    const bool verified=status==Status::ok &&
        after.visit(root->GetDown(),0,0) && after.precedes(request.sequence) &&
        after.nodes==tree.nodes && after.parents==tree.parents &&
        after_materials.collect(doc,request.sequence,after) && after_materials.nodes==materials.nodes &&
        ob_discovered::invoke(policy.readback,reader,{},result)==Status::ok &&
        discovery_owner::matches(policy,wanted,result);
    if(!doc->EndUndo())return Status::failed;
    if(!verified) {
        doc->DoUndo(); // uncertainty always retires this isolated native session
        return Status::failed;
    }
    return Status::ok;
}
#endif
} // namespace omni
#include "omni_contextual_owner.h"
namespace omni {
// Shared native owner entrypoint. The old command carrier is only an
// adapter; the native-only worker does not encode requests in scene names.
inline bool persistent_scene_exchange(BaseDocument* doc,const std::string& input,std::string& response_text,contextual::Owner* context=nullptr) {
    response_text.clear();
    if(!doc || !GeIsMainThread()) return false;
    auto* root=doc->GetFirstObject();
    if(!root || root->GetType()!=Onull || root->GetNext()) return false;
    const std::string normal_prefix="OmniBridge Session Challenge ";
    const std::string resume_prefix="OmniBridge Resume Challenge ";
    const bool resume=input.compare(0,resume_prefix.size(),resume_prefix)==0;
    const auto& prefix=resume?resume_prefix:normal_prefix;
    const auto offset=prefix.size()+33;
    if(input.compare(0,prefix.size(),prefix)!=0 || input.size()<offset+64 ||
       input.size()>offset+2*typed_wire::max_request || input[offset-1]!=' ' ||
       (input.size()-offset)%2) return false;
    const bool typed=input.compare(offset,8,"4f423033")==0;
    if(!typed && input.size()!=offset+72 && input.size()!=offset+80)return false;
    const auto nonce=input.substr(prefix.size(),32);
    for(char ch:nonce) if(rpc_hex(ch)<0) return false;
    wire::Batch batch;
    batch.count=1;
    auto parse=[&](auto& frame) {
        if(input.size()!=offset+2*frame.size())return false;
        for(std::size_t j=0;j<frame.size();++j) {
            const int hi=rpc_hex(input[offset+2*j]),lo=rpc_hex(input[offset+2*j+1]);
            if(hi<0||lo<0) return false;
            frame[j]=static_cast<std::uint8_t>(16*hi+lo);
        }
        return true;
    };
    // All three frame versions share one sequence/nonce ledger.
    static SceneSessions<BaseDocument,SceneTransaction> sessions;
    if(typed) {
        std::array<std::uint8_t,typed_wire::max_request> storage{};
        auto raw=std::span<std::uint8_t>(storage.data(),(input.size()-offset)/2);
        typed_wire::Request request;
        if(!parse(raw) || !typed_wire::decode(raw,request) || request.sequence>ob_scene::scene_limit) return false;
        SceneNodes initial;
        SceneMaterials materials;
        if(resume && (!initial.visit(root->GetDown(),0,0) || !initial.precedes(request.sequence) ||
                      !materials.collect(doc,request.sequence,initial))) return false;
        auto* slot=sessions.acquire(doc,nonce,request.sequence,resume);
        if(!slot) return false;
        typed_wire::Response response;
        auto owner=[&](const typed_wire::Request& decoded,native_call::Result& value) {
            const auto id=decoded.identity().substr(3);
            if(context)if(const auto* policy=contextual::find(decoded.identity())) {
                if(slot->transaction.active)return native_call::Status::invalid_arguments;
                return context->invoke(root,*policy,decoded,value);
            }
            const auto* write=signature_wire::write_policy(signature_wire::direct_writes,id);
            if(write) {if(context)context->invalidate();return typed_scene_write(doc,root,slot->transaction,*write,decoded,value);}
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
            if(const auto* policy=discovery_owner::find_mutation(ob_discovered::mutations,decoded.identity())) {
                if(slot->transaction.active)return native_call::Status::invalid_arguments;
                if(context)context->invalidate();
                return typed_discovery_write(doc,root,slot->transaction,*policy,decoded,value);
            }
#endif
            // Discovery reviews are admitted only outside edit transactions.
            if(slot->transaction.active && !signature_wire::read_policy(signature_wire::direct_reads,id))
                return native_call::Status::invalid_arguments;
            return typed_scene_read(doc,root,decoded,value);
        };
        if(!typed_wire::owner_exchange(raw,owner,response)) { sessions.retire(*slot); return false; }
        slot->sequence=request.sequence;
        if(response.bytes[28]==1 || response.bytes[28]==4) sessions.retire(*slot);
        std::string reply="OmniBridge Session Response "+nonce+" ";
        constexpr char hex[]="0123456789abcdef";
        for(std::size_t i=0;i<response.size;++i) {
            const auto b=response.bytes[i];reply+=hex[b>>4];reply+=hex[b&15];
        }
        response_text=std::move(reply);
        return true;
    }
    const signature_wire::ReadPolicy* direct=nullptr;
    const signature_wire::WritePolicy* write=nullptr;
    if(input.size()==offset+80) {
        signature_wire::Request native{};
        const signature_wire::Route* selected=nullptr;
        if(!parse(native) || !signature_wire::decode(native,signature_wire::managed_routes,batch.frames[0],&selected))
            return false;
        direct=signature_wire::read_policy(signature_wire::direct_reads,selected->id);
        write=signature_wire::write_policy(signature_wire::direct_writes,selected->id);
        if(bool(direct)==bool(write)) return false;
    } else if(!parse(batch.frames[0])) return false;
    // The trusted host verifies the managed checkpoint before a resume.
    // The native side independently checks sequence, ownership and topology.
    const auto seq=wire::read_u32(batch.frames[0],4);
    if(!seq || seq>ob_scene::scene_limit) return false;
    SceneNodes initial;
    SceneMaterials initial_materials;
    if(resume && (!initial.visit(root->GetDown(),0,0) || !initial.precedes(seq) ||
                  !initial_materials.collect(doc,seq,initial))) return false;
    auto* slot=sessions.acquire(doc,nonce,seq,resume);
    if(!slot) return false;
    auto& transaction=slot->transaction;
    if(context) {
        const auto opcode=wire::read_u32(batch.frames[0],8);
        // Reads are stable except preview/render evaluation; every other
        // operation conservatively expires nested resource handles.
        if(write||(!direct && opcode!=6&&opcode!=8&&opcode!=9&&opcode!=11&&opcode!=13&&opcode!=15&&opcode!=18&&opcode!=22&&opcode!=24&&opcode!=28&&opcode!=30&&opcode!=32&&opcode!=48&&opcode!=52&&opcode!=53))context->invalidate();
    }
    wire::BatchResult result;
    auto execute=[&](const wire::Batch& in) {
        wire::BatchResult out;
        if(in.count!=1) return out;
        out.frames[0]=scene_dispatch(doc,root,in.frames[0],transaction,out.payloads[0],direct,write);
        out.count=1; out.completed=true;
        return out;
    };
    if(!headless_mailbox_exchange_with(batch,result,execute)) { sessions.retire(*slot); return false; }
    slot->sequence=seq;
    const auto status=wire::read_u32(result.frames[0],8);
    if(status==static_cast<std::uint32_t>(wire::Code::uncertain) ||
       (status==0 && wire::read_u32(batch.frames[0],8)==10)) sessions.retire(*slot);
    std::string reply="OmniBridge Session Response "+nonce+" ";
    const char hex[]="0123456789abcdef";
    for(auto b:result.frames[0]) { reply+=hex[b>>4]; reply+=hex[b&15]; }
    const auto& payload=result.payloads[0];
    for(std::size_t i=0;i<payload.size;++i) {
        const auto b=payload.bytes[i]; reply+=hex[b>>4]; reply+=hex[b&15];
    }
    response_text=std::move(reply);
    return true;
}
// Legacy command adapter retained solely for the historical acceptance
// harness. Native transport calls persistent_scene_exchange directly.
inline bool persistent_scene_command(BaseDocument* doc) {
    if(!doc || !GeIsMainThread()) return false;
    auto* root=doc->GetFirstObject();
    if(!root) return false;
    std::array<maxon::Char,512> bytes{};
    auto converted=root->GetName().GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
    if(converted==maxon::FAILED || converted.GetValue()<0 || converted.GetValue()>=static_cast<maxon::Int>(bytes.size())) return false;
    std::string response_text;
    if(!persistent_scene_exchange(doc,std::string(bytes.data(),static_cast<std::size_t>(converted.GetValue())),response_text)) return false;
    maxon::String receipt;
    if(receipt.SetCString(response_text.c_str())==maxon::FAILED) return false;
    root->SetName(receipt);
    if(root->GetName()!=receipt) return false;
    GePrint(maxon::String("OmniBridge: persistent native operation completed"));
    return true;
}
}
