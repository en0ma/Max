#pragma once
// Generic native description/GeData adapters. Included after external Scope.
#include "customgui_inexclude.h"
#include "omni_description_selector.h"
#include "omni_description_page.h"
#include "omni_cycle_payload.h"
#include "omni_key_data.h"
#include "omni_render_resources.h"
#include "omni_multipass_parameter.h"
#include "omni_generated_parameter_symbols.h"
#if __has_include("description/oremesh.h")
#include "description/oremesh.h"
#include "description/obend.h"
#else
#include "c4d_objects/description/oremesh.h"
#include "c4d_objects/description/obend.h"
#endif
namespace omni::external {
namespace modeling { class ClosedSource; }
class ParameterOwner {
    friend class modeling::ClosedSource;
    // Reserve a disjoint internal range for the shader's preorder position.
    // The session lease itself must never be compared across document reloads.
    static constexpr std::uint32_t shader_base=0x30000000u;
    static std::uint32_t shader_position(BaseList2D* root,const BaseList2D* value,BaseShader*& result){
        if(!value)return 0;
        Observation::Row row;
        std::vector<BaseShader*> seen;
        if(!Observation::observe_shaders(root->GetFirstShader(),0,row,seen))return 0;
        for(std::size_t i=0;i<seen.size();++i)if(seen[i]==value&&seen[i]->GetDocument()==root->GetDocument()){
            result=seen[i];return shader_base+1+static_cast<std::uint32_t>(i);
        }
        return 0;
    }
    struct Edit {
        std::uint32_t receiver=0;
        std::string path;
        GeData value;
        Int32 dtype=0;
        std::uint32_t link_target=0;
        native_call::FlaggedLinks links{};
        bool empty_link_data=false;
        std::vector<double> link_snapshot;
        std::vector<std::uint32_t> link_references;
    };
    std::vector<Edit> edits;
    struct TagEdit {
        unsigned owner=0;std::size_t ordinal=0;Int32 type=0;maxon::String name;
        std::string path;Int32 dtype=0;GeData value;
        unsigned link_target=0;
    };
    std::vector<TagEdit> tag_edits;
    struct ShapeValue {std::string path;Int32 dtype=0;std::vector<double> values;std::string group,ident;};
    struct ShapeEdit {TagEdit tag;std::vector<std::pair<std::string,Int32>> rows;std::vector<std::vector<ShapeValue>> created;};
    std::vector<ShapeEdit> tag_shapes;
    static bool tag_values(const Scope& scope,BaseTag* tag,std::vector<ShapeValue>& rows){
        rows.clear();omni::DescriptionGuard guard;
        if(!guard.desc||!tag->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return false;
        guard.cursor=guard.desc->BrowseInit();if(!guard.cursor)return false;
        const BaseContainer* info=nullptr;DescID id,group;int visited=0;
        while(guard.desc->GetNext(guard.cursor,&info,id,group)){
            if(++visited>4096)return false;
            if(!info||info->GetBool(DESC_HIDE)||id.GetDepth()!=1)continue;
            const auto dtype=id[0].dtype;
            if(!supported(dtype))continue;
            if(dtype==DTYPE_SUBCONTAINER||dtype==CUSTOMDATATYPE_INEXCLUDE_LIST||rows.size()>=512)return false;
            GeData data;Result checked;
            if(!tag->GetParameter(id,data,DESCFLAGS_GET::NONE)||!scalar_result(dtype,data,checked,scope,scope.document))return false;
            gedata_observation::Snapshot observed;
            if(dtype==DTYPE_BASELISTLINK){
                const auto* target=data.GetLink(scope.document);const auto ident=scope.identity(target);
                if((target&&!ident)||!observed.add(ident))return false;
            }else if(!gedata_observation::value(data,scope.document,[&](const BaseList2D* p){return scope.identity(p);},observed))return false;
            const auto path=path_for(id);
            if(path.empty()||std::any_of(rows.begin(),rows.end(),[&](const auto& row){return row.path==path;}))return false;
            const auto text=omni::convert_text(info->GetString(DESC_IDENT));
            const std::string ident=text.kind==omni::ValueKind::text?std::string(text.text.data(),text.text_size):std::string();
            rows.push_back({path,dtype,std::move(observed.tokens),path_for(group),ident});
        }
        return true;
    }
    static auto shape(const std::vector<ShapeValue>& rows){
        std::vector<std::pair<std::string,Int32>> result;
        for(const auto& row:rows)result.emplace_back(row.path,row.dtype);
        return result;
    }
    static BaseTag* locate_tag(const Scope& scope,const TagEdit& edit){
        const auto* owner=scope.get(edit.owner);
        if(!owner||!owner->object)return nullptr;
        std::size_t ordinal=0;
        for(auto* tag=owner->object->GetFirstTag();tag&&ordinal<1024;tag=tag->GetNext(),++ordinal)
            if(ordinal==edit.ordinal)return tag->GetType()==edit.type&&tag->GetName()==edit.name?tag:nullptr;
        return nullptr;
    }
    bool remember_tag(const Scope& scope,BaseTag* tag,const std::string& path,Int32 dtype,const GeData& value){
        TagEdit record;record.owner=scope.identity(tag->GetObject());record.type=tag->GetType();record.name=tag->GetName();
        record.path=path;record.dtype=dtype;bool found=false;
        for(auto* p=tag->GetObject()->GetFirstTag();p&&record.ordinal<1024;p=p->GetNext(),++record.ordinal)if(p==tag){found=true;break;}
        if(!found||!record.owner)return false;
        if(dtype==DTYPE_BASELISTLINK){
            const auto* node=value.GetLink(scope.document);record.link_target=scope.identity(node);
            if(node&&!record.link_target)return false;
        }else record.value=value;
        for(auto& edit:tag_edits)if(edit.owner==record.owner&&edit.ordinal==record.ordinal&&edit.path==path){edit=record;return true;}
        if(tag_edits.size()>=256)return false;
        tag_edits.push_back(record);return true;
    }
    static bool psr_only(BaseTag* tag){
        if(!tag||tag->GetType()!=Tcaconstraint)return false;
        for(Int32 mode:{ID_CA_CONSTRAINT_TAG_PSR,ID_CA_CONSTRAINT_TAG_PARENT,ID_CA_CONSTRAINT_TAG_UP,ID_CA_CONSTRAINT_TAG_AIM,
                        ID_CA_CONSTRAINT_TAG_CLAMP,ID_CA_CONSTRAINT_TAG_SPRING,ID_CA_CONSTRAINT_TAG_MIRROR,ID_CA_CONSTRAINT_TAG_COLLISION}){
            GeData enabled;DescID id;id.PushId(DescLevel(mode,DTYPE_BOOL,0));
            if(!tag->GetParameter(id,enabled,DESCFLAGS_GET::NONE)||enabled.GetType()!=DA_LONG||enabled.GetInt32()!=(mode==ID_CA_CONSTRAINT_TAG_PSR?1:0))return false;
        }
        return true;
    }
    static bool psr_button(BaseTag* tag,bool removing,const std::string& path,DescID& button){
        omni::DescriptionGuard guard;
        if(!guard.desc||!tag->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return false;
        guard.cursor=guard.desc->BrowseInit();if(!guard.cursor)return false;
        const BaseContainer* info=nullptr;DescID id,group;int visited=0;bool matched=false;
        while(guard.desc->GetNext(guard.cursor,&info,id,group)){
            if(++visited>4096)return false;
            if(id.GetDepth()!=1||id[0].id!=(removing?ID_CA_CONSTRAINT_TAG_PSR_REMOVE:ID_CA_CONSTRAINT_TAG_PSR_ADD)||id[0].dtype!=DTYPE_BUTTON||path_for(id)!=path)continue;
            GeData unused;
            if(matched||!info||info->GetBool(DESC_HIDE)||!tag->GetEnabling(id,unused,DESCFLAGS_ENABLE::NONE,info))return false;
            matched=true;button=id;
        }
        return matched;
    }
    static bool target_groups(BaseTag* tag,const std::vector<ShapeValue>& rows,std::vector<std::vector<std::size_t>>& groups){
        if(!rig_groups(rows,[](const auto& r){return r.dtype==DTYPE_BASELISTLINK;},[](const auto& r){return r.dtype==DTYPE_REAL;},
                       [](const auto& r){return r.dtype==DTYPE_BOOL||
                           (!r.ident.empty()&&(r.dtype==DTYPE_LONG||r.dtype==DTYPE_VECTOR));},groups))return false;
        // The primitive projection intentionally omits opaque custom values.
        // Such a field in a target group must block logical row operations.
        omni::DescriptionGuard guard;
        if(!guard.desc||!tag->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return false;
        guard.cursor=guard.desc->BrowseInit();if(!guard.cursor)return false;
        const BaseContainer* info=nullptr;DescID id,parent;int visited=0;
        while(guard.desc->GetNext(guard.cursor,&info,id,parent)){
            if(++visited>4096)return false;
            if(!info||info->GetBool(DESC_HIDE))continue;
            if(!rig_group_field(rows,groups,path_for(id),path_for(parent)))return false;
        }
        return true;
    }
    static bool target_prior(const Scope& scope,BaseTag* tag,const std::vector<ShapeValue>& rows,
                             const std::vector<std::vector<std::size_t>>& groups,const std::vector<unsigned>& prior,
                             const native_call::RealBuffer& values){
        if(groups.size()<2||groups.size()>16||prior.size()!=groups.size())return false;
        RigPrior payload(values.values);
        for(std::size_t g=0;g<groups.size();++g){
            if(prior[g]){
                const auto* target=scope.get(prior[g]);
                if(!target||!target->object)return false;
            }
            std::vector<std::size_t> fields;
            for(auto i:groups[g]){
                if(rows[i].dtype==DTYPE_BASELISTLINK&&rows[i].values!=std::vector<double>{double(prior[g])})return false;
                if(rows[i].dtype==DTYPE_REAL)fields.push_back(i);
            }
            for(auto i:groups[g])if(rows[i].dtype==DTYPE_BOOL)fields.push_back(i);
            const auto flags=fields.size()-1; // rig_groups requires exactly one real weight.
            for(auto i:groups[g])if(rows[i].dtype==DTYPE_LONG||rows[i].dtype==DTYPE_VECTOR)fields.push_back(i);
            if(!payload.row(flags,fields.size()-1-flags))return false;
            for(auto i:fields){
                DescID id;BaseContainer metadata;Int32 dtype=0;GeData data;
                if(resolve(tag,rows[i].path,id,metadata,dtype)!=Lookup::found||
                   dtype!=rows[i].dtype||!tag->GetParameter(id,data,DESCFLAGS_GET::NONE))return false;
                if(dtype==DTYPE_LONG||dtype==DTYPE_VECTOR){
                    if(id.GetDepth()!=1||!payload.path(id[0].id,dtype,id[0].creator))return false;
                    if(dtype==DTYPE_LONG){
                        if(data.GetType()!=DA_LONG||!payload.take(data.GetInt32()))return false;
                    }else{
                        if(data.GetType()!=DA_VECTOR)return false;
                        const auto v=data.GetVector();
                        for(double component:{v.x,v.y,v.z})if(!std::isfinite(component)||std::abs(component)>1e12||!payload.take(component))return false;
                    }
                    continue;
                }
                if(data.GetType()!=(dtype==DTYPE_REAL?DA_REAL:DA_LONG))return false;
                const double actual=dtype==DTYPE_REAL?data.GetFloat():double(data.GetInt32());
                if(!payload.take(actual)||actual<0||actual>1)return false;
            }
        }
        return payload.done();
    }
    static std::string path_for(const DescID& id){
        const auto count=id.GetDepth();
        if(count<1||count>16)return {};
        std::string path;
        for(Int32 i=0;i<count;++i){
            const auto level=id[i];
            if(i)path+="/";
            path+=std::to_string(level.id)+":"+std::to_string(level.dtype)+":"+std::to_string(level.creator);
        }
        if(path.size()>native_call::TextValue::max_size)return {};
        return path;
    }
    static bool supported(Int32 dtype){
        return dtype==DTYPE_FILENAME||dtype==DTYPE_SUBCONTAINER||dtype==DTYPE_BOOL||dtype==DTYPE_LONG||dtype==DTYPE_REAL||
               dtype==DTYPE_VECTOR||dtype==DTYPE_COLOR||dtype==DTYPE_STRING||dtype==DTYPE_MATRIX||dtype==DTYPE_TIME||dtype==DTYPE_BASELISTLINK||dtype==CUSTOMDATATYPE_INEXCLUDE_LIST;
    }
    static native_call::MatrixValue matrix_value(const Matrix& m){
        const auto& o=m.off;const auto& a=m.sqmat.v1;const auto& b=m.sqmat.v2;const auto& c=m.sqmat.v3;
        return {o.x,o.y,o.z,a.x,a.y,a.z,b.x,b.y,b.z,c.x,c.y,c.z};
    }
    // Copy the logical link targets and flag metadata rather than retaining
    // GeData-owned pointers in the persistence journal.
    static bool copy_links(const GeData& data,const Scope& scope,const BaseDocument* doc,native_call::FlaggedLinks& out){
        out={};
        if(!doc||data.GetType()!=CUSTOMDATATYPE_INEXCLUDE_LIST)return false;
        const auto* list=data.GetCustomDataType<InExcludeData>();
        if(!list)return false;
        const auto count=list->GetObjectCount();
        if(count<0||count>static_cast<Int32>(out.limit))return false;
        out.count=static_cast<std::size_t>(count);out.flag_count=list->GetFlagCount();out.default_flags=list->GetDefaultFlag();
        for(Int32 i=0;i<count;++i){
            out.ids[i]=scope.identity(list->ObjectFromIndex(doc,i));
            out.flags[i]=list->GetFlags(i);
            const auto* entry=scope.get(out.ids[i]);
            if(!entry||!entry->object)return false;
        }
        return native_call::valid_links(out);
    }
    static bool link_snapshot(const GeData& data,const Scope& scope,const BaseDocument* doc,gedata_observation::Snapshot& out){
        return gedata_observation::value(data,doc,[&](const BaseList2D* p){return scope.identity(p);},out);
    }
    static bool empty_link_data(const GeData& data){
        if(data.GetType()!=CUSTOMDATATYPE_INEXCLUDE_LIST)return false;
        const auto* list=data.GetCustomDataType<InExcludeData>();
        if(!list)return false;
        for(Int32 i=0;i<list->GetObjectCount();++i){
            const auto* entry=list->GetData(i);
            if(entry&&entry->GetIndexId(0)!=NOTOK)return false;
        }
        return true;
    }
    static bool prepare_links(const GeData& before,const native_call::Scalar& scalar,const Scope& scope,const BaseDocument* doc,GeData& desired,bool& empty_data){
        if(!valid_arg<native_call::FlaggedLinks>(scalar))return false;
        native_call::FlaggedLinks old;
        if(!copy_links(before,scope,doc,old))return false;
        const auto& wanted=std::get<native_call::FlaggedLinks>(scalar);
        // Preserve list-wide metadata. Membership replacement/reordering is
        // safe only for lists with no opaque per-entry container data.
        if(old.flag_count!=wanted.flag_count||old.default_flags!=wanted.default_flags)return false;
        bool same_members=old.count==wanted.count;
        for(std::size_t i=0;i<old.count&&same_members;++i)if(old.ids[i]!=wanted.ids[i])same_members=false;
        empty_data=empty_link_data(before);
        if(!same_members&&!empty_data)return false;
        desired=before;
        auto* list=desired.GetCustomDataTypeWritable<InExcludeData>();
        if(!list)return false;
        if(!same_members)for(Int32 i=list->GetObjectCount();i>0;--i)if(!list->DeleteObject(i-1))return false;
        for(std::size_t i=0;i<wanted.count;++i){
            const auto* target=scope.get(wanted.ids[i]);
            if(!target||!target->object)return false;
            if(same_members)list->SetFlags(static_cast<Int32>(i),wanted.flags[i]);
            else if(!list->InsertObject(target->node,wanted.flags[i]))return false;
        }
        if(same_members){
            const auto* original=before.GetCustomDataType<InExcludeData>();
            for(Int32 i=0;i<static_cast<Int32>(old.count);++i){
                gedata_observation::Snapshot a;
                gedata_observation::Snapshot b;
                auto resolve=[&](const BaseList2D* p){return scope.identity(p);};
                if(!gedata_observation::container(original->GetData(i),doc,resolve,a)||
                   !gedata_observation::container(list->GetData(i),doc,resolve,b)||a.tokens!=b.tokens)return false;
            }
        }
        native_call::FlaggedLinks copied;
        return copy_links(desired,scope,doc,copied)&&native_call::same_links(wanted,copied)&&
               (!empty_data||empty_link_data(desired));
    }
    static bool scalar_result(Int32 dtype,const GeData& value,Result& out,const Scope& scope,const BaseDocument* doc){
        if((dtype==DTYPE_SUBCONTAINER&&value.GetType()==DA_CONTAINER)||(dtype==DTYPE_FILENAME&&value.GetType()==DA_FILENAME)){
            native_call::RealBuffer buffer;
            if(!curve_observation::key_data(value,doc,[&](const BaseList2D* p){return scope.identity(p);},buffer.values))return false;
            out=std::move(buffer);return true;
        }
        if(dtype==CUSTOMDATATYPE_INEXCLUDE_LIST){
            native_call::FlaggedLinks links;
            if(!copy_links(value,scope,doc,links))return false;
            out=links;return true;
        }
        if(dtype==DTYPE_BASELISTLINK&&value.GetType()==DA_ALIASLINK&&doc){
            const auto* target=value.GetLink(doc);
            const auto id=scope.identity(target);
            if(target&&!id)return false;
            out=ResourceValue{id};return true;
        }
        if(dtype==DTYPE_BOOL&&value.GetType()==DA_LONG){
            const auto actual=value.GetInt32();
            if(actual!=0&&actual!=1)return false;
            out=actual!=0;return true;
        }
        if(dtype==DTYPE_LONG&&value.GetType()==DA_LONG){
            out=std::array<std::int32_t,1>{value.GetInt32()};return true;
        }
        if(dtype==DTYPE_LONG&&value.GetType()==DA_LLONG){
            out=native_call::Int64Value{value.GetInt64()};return true;
        }
        if(dtype==DTYPE_TIME&&value.GetType()==DA_TIME){
            const auto& t=value.GetTime();
            native_call::TimeValue v{t.GetNumerator(),t.GetDenominator()};
            if(!native_call::valid_time(v))return false;
            out=v;return true;
        }
        if(dtype==DTYPE_MATRIX&&value.GetType()==DA_MATRIX){
            const auto v=matrix_value(value.GetMatrix());
            for(auto x:v)if(!std::isfinite(x))return false;
            out=v;return true;
        }
        if(dtype==DTYPE_REAL&&value.GetType()==DA_REAL&&std::isfinite(value.GetFloat())){
            out=std::array<double,1>{value.GetFloat()};return true;
        }
        if((dtype==DTYPE_VECTOR||dtype==DTYPE_COLOR)&&value.GetType()==DA_VECTOR){
            const auto v=copied(value.GetVector());
            if(!equal_vector(v,v))return false;
            out=v;return true;
        }
        if(dtype==DTYPE_STRING&&value.GetType()==DA_STRING){
            const auto converted=omni::convert_text(value.GetString());
            if(converted.kind!=omni::ValueKind::text||converted.text_size>TextValue::max_size)return false;
            native_call::Utf8Value text{std::string(converted.text.data(),converted.text_size)};
            if(!native_call::valid_utf8(text))return false;
            out=std::move(text);return true;
        }
        return false;
    }
    static bool same(Int32 dtype,const GeData& a,const GeData& b){
        if(a.GetType()!=b.GetType())return false;
        if(dtype==DTYPE_LONG&&a.GetType()==DA_LLONG)return a.GetInt64()==b.GetInt64();
        if(dtype==DTYPE_TIME)return a.GetType()==DA_TIME&&a.GetTime()==b.GetTime();
        if(dtype==DTYPE_MATRIX){
            if(a.GetType()!=DA_MATRIX)return false;
            const auto x=matrix_value(a.GetMatrix());const auto y=matrix_value(b.GetMatrix());
            for(std::size_t i=0;i<x.size();++i)if(!near(x[i],y[i]))return false;
            return true;
        }
        if(dtype==DTYPE_BOOL||dtype==DTYPE_LONG)return a.GetType()==DA_LONG&&a.GetInt32()==b.GetInt32();
        if(dtype==DTYPE_REAL)return a.GetType()==DA_REAL&&near(a.GetFloat(),b.GetFloat());
        if(dtype==DTYPE_VECTOR||dtype==DTYPE_COLOR)return a.GetType()==DA_VECTOR&&equal_vector(copied(a.GetVector()),copied(b.GetVector()));
        if(dtype==DTYPE_STRING)return a.GetType()==DA_STRING&&a.GetString()==b.GetString();
        return false;
    }
    static bool to_data(Int32 dtype,const native_call::Scalar& scalar,GeData& result,const Scope& scope){
        if(dtype==DTYPE_BASELISTLINK){
            if(valid_arg<native_call::NullValue>(scalar)){result.SetBaseList2D(nullptr);return true;}
            if(!valid_arg<ResourceValue>(scalar))return false;
            const auto* target=scope.get(std::get<ResourceValue>(scalar).id);
            if(!target)return false;
            result.SetBaseList2D(target->node);return true;
        }
        if(dtype==DTYPE_BOOL&&valid_arg<bool>(scalar)){
            result=GeData(static_cast<Int32>(std::get<bool>(scalar)));return true;
        }
        if(dtype==DTYPE_LONG&&valid_arg<std::int32_t>(scalar)){
            result=GeData(std::get<std::int32_t>(scalar));return true;
        }
        if(dtype==DTYPE_LONG&&valid_arg<native_call::Int64Value>(scalar)){
            result.SetInt64(std::get<native_call::Int64Value>(scalar).value);return true;
        }
        if(dtype==DTYPE_TIME&&valid_arg<native_call::TimeValue>(scalar)){
            const auto t=std::get<native_call::TimeValue>(scalar);
            result.SetBaseTime(BaseTime(t.numerator,t.denominator));return true;
        }
        if(dtype==DTYPE_MATRIX&&valid_arg<native_call::MatrixValue>(scalar)){
            const auto v=std::get<native_call::MatrixValue>(scalar);
            for(auto x:v)if(std::abs(x)>1e12)return false;
            Matrix m;m.off=Vector(v[0],v[1],v[2]);
            m.sqmat.v1=Vector(v[3],v[4],v[5]);m.sqmat.v2=Vector(v[6],v[7],v[8]);m.sqmat.v3=Vector(v[9],v[10],v[11]);
            result.SetMatrix(m);return true;
        }
        if(dtype==DTYPE_REAL&&valid_arg<double>(scalar)){
            const auto value=std::get<double>(scalar);
            if(std::abs(value)>1e12)return false;
            result=GeData(value);return true;
        }
        if((dtype==DTYPE_VECTOR||dtype==DTYPE_COLOR)&&valid_arg<VectorValue>(scalar)){
            const auto v=std::get<VectorValue>(scalar);
            for(auto x:v)if(std::abs(x)>1e12||(dtype==DTYPE_COLOR&&(x<0||x>1)))return false;
            result=GeData(Vector(v[0],v[1],v[2]));return true;
        }
        if(dtype==DTYPE_STRING&&(valid_arg<TextValue>(scalar)||valid_arg<native_call::Utf8Value>(scalar))){
            const auto& text=std::holds_alternative<TextValue>(scalar)?std::get<TextValue>(scalar).value:std::get<native_call::Utf8Value>(scalar).value;
            maxon::String value(text.c_str());
            const auto roundtrip=omni::convert_text(value);
            if(roundtrip.kind!=omni::ValueKind::text||std::string(roundtrip.text.data(),roundtrip.text_size)!=text)return false;
            result=GeData(value);return true;
        }
        return false;
    }
    static bool container_snapshot(const GeData& data,const Scope& scope,gedata_observation::Snapshot& result){
        return data.GetType()==DA_CONTAINER&&gedata_observation::value(data,scope.document,
            [&](const BaseList2D* node){return scope.identity(node);},result);
    }
    static bool patch_container(GeData& data,const Scope& scope,const native_call::Scalar& scalar,
                                const std::vector<Int32>& path,std::size_t depth=0){
        if(data.GetType()!=DA_CONTAINER||depth>=path.size()||path.size()>3)return false;
        auto* container=data.GetContainerWritable();
        const auto index=path[depth];
        if(!container||index<0||index>=256)return false;
        const auto* old=container->GetIndexData(index);
        if(!old)return false;
        GeData replacement=*old;
        if(depth+1<path.size()){
            if(!patch_container(replacement,scope,scalar,path,depth+1))return false;
        }else{
            Int32 dtype=0;
            switch(old->GetType()){
                case DA_LONG:case DA_LLONG:dtype=DTYPE_LONG;break;
                case DA_REAL:dtype=DTYPE_REAL;break;
                case DA_VECTOR:dtype=DTYPE_VECTOR;break;
                case DA_MATRIX:dtype=DTYPE_MATRIX;break;
                case DA_TIME:dtype=DTYPE_TIME;break;
                case DA_STRING:dtype=DTYPE_STRING;break;
                default:return false;
            }
            if(!to_data(dtype,scalar,replacement,scope)||replacement.GetType()!=old->GetType())return false;
        }
        return container->SetIndexData(index,replacement);
    }
    enum class Lookup { found, absent, failed };
    static Lookup resolve(BaseList2D* node,const std::string& path,DescID& resolved,BaseContainer& metadata,Int32& dtype,bool fields=false){
        if(!node||path.empty())return Lookup::absent;
        omni::DescriptionGuard guard;
        if(!guard.desc||!node->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return Lookup::failed;
        guard.cursor=guard.desc->BrowseInit();
        if(!guard.cursor)return Lookup::failed;
        const BaseContainer* info=nullptr;
        DescID id;
        DescID group;
        bool matched=false;
        std::size_t visited=0;
        while(guard.desc->GetNext(guard.cursor,&info,id,group)){
            if(visited++>=description_selector::Page::scan_limit)return Lookup::failed;
            if(path_for(id)!=path)continue;
            if(matched||!info)return Lookup::failed;
            matched=true;
            if(info->GetBool(DESC_HIDE))return Lookup::absent;
            dtype=id[id.GetDepth()-1].dtype;
            if(!(fields?dtype==CUSTOMDATATYPE_FIELDLIST:supported(dtype)))return Lookup::absent;
            resolved=id;
            metadata=*info;
        }
        return matched?Lookup::found:Lookup::absent;
    }
#include "omni_property_metadata.h"
    using Page=description_selector::Page;
    static Status cycle_page(BaseList2D* node,const std::string& path,const native_call::IndexBuffer& args,Page& page,Result& out){
        DescID id;
        BaseContainer info;
        Int32 dtype=0;
        const auto lookup=resolve(node,path,id,info,dtype);
        if(lookup==Lookup::failed)return Status::failed;
        const auto* data=info.GetDataPointer(DESC_CYCLE);
        if(lookup==Lookup::absent||!data){out=VoidValue{};return Status::ok;}
        if(data->GetType()!=DA_CONTAINER||!data->GetContainer())return Status::failed;
        const auto* cycle=data->GetContainer();
        for(std::size_t i=2;i<args.values.size();++i){
            const auto* entry=cycle->GetIndexData(args.values[i]);
            if(!entry||entry->GetType()!=DA_CONTAINER||!entry->GetContainer())return Status::invalid_arguments;
            cycle=entry->GetContainer();
        }
        // Symbols are help-export identifiers. Only pair them by exact ID
        // on the top-level cycle, never by ordinal or translated label.
        const auto* symbols=info.GetDataPointer(DESC_CYCLESYMBOLS);
        page.buffer.values[0]=3;
        for(Int32 i=page.offset;;++i){
            const auto* entry=cycle->GetIndexData(i);
            if(!entry)break;
            if(i>=Page::scan_limit)return Status::failed;
            if(page.full()){page.more();break;}
            auto kind=Page::unknown;
            std::string label;
            bool present=false;
            if(entry->GetType()==DA_CONTAINER&&entry->GetContainer())kind=Page::group;
            if(entry->GetType()==DA_STRING){
                const auto name=entry->GetString();
                const auto text=omni::convert_text(name);
                present=text.kind==omni::ValueKind::text;
                if(present)label.assign(text.text.data(),text.text_size);
                kind=name.GetLength()==0?Page::separator:Page::option;
            }
            const auto id=cycle->GetIndexId(i);
            if(!page.choice(id,kind,label,present))return Status::failed;
            std::string symbol;
            if(args.values.size()==2&&symbols&&symbols->GetType()==DA_CONTAINER&&symbols->GetContainer()){
                const auto* name=symbols->GetContainer()->GetDataPointer(id);
                if(name&&name->GetType()==DA_STRING){
                    const auto text=omni::convert_text(name->GetString());
                    if(text.kind==omni::ValueKind::text)symbol.assign(text.text.data(),text.text_size);
                }
            }
            page.text(symbol,!symbol.empty());
            page.buffer.values.push_back(entry->GetType());
            if(entry->GetType()==DA_FILENAME){
                const auto text=omni::convert_text(entry->GetFilename().GetString());
                const std::string path(text.text.data(),text.text_size);
                if(text.kind==omni::ValueKind::text&&native_call::valid_utf8({path})){
                    page.buffer.values.push_back(7);
                    page.text(path);
                }else page.buffer.values.push_back(0);
            }else description_selector::cycle_payload(*entry,page.buffer.values);
            if(!native_call::valid_buffer(page.buffer))return Status::failed;
        }
        out=std::move(page.buffer);
        return Status::ok;
    }
    static Status describe(BaseList2D* node,const typed_wire::Request& r,Result& out,bool buttons=false){
        if((r.count!=2&&r.count!=3)||!valid_arg<Int32>(r.arguments[1])||std::get<Int32>(r.arguments[1])!=0)return Status::invalid_arguments;
        Page page;
        const bool paged=valid_arg<native_call::IndexBuffer>(r.arguments[0]);
        if(r.count==3&&!paged)return Status::invalid_arguments;
        Int32 index=-1;
        Int32 symbol=0;
        description_selector::Query query;
        if(paged){
            const auto& args=std::get<native_call::IndexBuffer>(r.arguments[0]);
            if(!page.begin(args,r.count==3))return Status::invalid_arguments;
            if(r.count==3){
                if(!valid_arg<TextValue>(r.arguments[2]))return Status::invalid_arguments;
                return cycle_page(node,std::get<TextValue>(r.arguments[2]).value,args,page,out);
            }
        }else if(valid_arg<TextValue>(r.arguments[0])){
            const auto& name=std::get<TextValue>(r.arguments[0]).value;
            if(name.find(':')!=std::string::npos&&!name.empty()&&(name[0]=='-'||(name[0]>='0'&&name[0]<='9')))return property_metadata(node,name,out);
            if(node->GetType()==Obend&&name=="BENDOBJECT_STRENGTH")symbol=BENDOBJECT_STRENGTH;
            else if(node->GetType()==Oremesh&&name=="ID_REMESH_GUIDE_SPLINES")symbol=ID_REMESH_GUIDE_SPLINES;
            else if(node->GetType()==Oremesh&&name=="ID_REMESHALGORITHM")symbol=ID_REMESHALGORITHM;
            else if(!query.parse(name))return Status::invalid_arguments;
            else index=query.index;
        }else{
            if(!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            index=std::get<Int32>(r.arguments[0]);
            if(index<0||index>=description_selector::limit)return Status::invalid_arguments;
        }
        omni::DescriptionGuard guard;
        if(!guard.desc||!node->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return Status::failed;
        guard.cursor=guard.desc->BrowseInit();
        if(!guard.cursor)return Status::failed;
        const BaseContainer* info=nullptr;
        DescID id;
        DescID group;
        Int32 visited=0;
        Int32 visible=0;
        std::string match;
        while(guard.desc->GetNext(guard.cursor,&info,id,group)){
            if(visited++>=description_selector::Page::scan_limit)return Status::failed;
            // FieldList values have a dedicated tree codec. Discover their
            // paths without admitting them to the scalar parameter codec.
            const bool reviewed_button=buttons&&id.GetDepth()==1&&id[0].dtype==DTYPE_BUTTON&&
                ((node->GetType()==Trigidbody&&(id[0].id==RIGIDBODY_PBD_DO_CALCULATE||id[0].id==RIGIDBODY_PBD_DELCACHE))||
                 (node->GetType()==Tcaconstraint&&(id[0].id==ID_CA_CONSTRAINT_TAG_PSR_ADD||id[0].id==ID_CA_CONSTRAINT_TAG_PSR_REMOVE)));
            if(!info||info->GetBool(DESC_HIDE)||id.GetDepth()<1||(!supported(id[id.GetDepth()-1].dtype)&&id[id.GetDepth()-1].dtype!=CUSTOMDATATYPE_FIELDLIST&&!reviewed_button))continue;
            auto path=path_for(id);
            if(path.empty()||path.size()>=TextValue::max_size)continue;
            if(paged){
                if(visible++<page.offset)continue;
                if(page.full()){page.more();break;}
                const auto key=omni::convert_text(info->GetString(DESC_IDENT));
                std::string ident;
                if(key.kind==omni::ValueKind::text)ident.assign(key.text.data(),key.text_size);
                if(!description_selector::identifier(ident))ident.clear();
                const auto label=omni::convert_text(info->GetString(DESC_NAME));
                if(!page.append(path,ident,std::string(label.text.data(),label.text_size),label.kind==omni::ValueKind::text,path_for(group)))return Status::failed;
                continue;
            }
            if(!query.ident.empty()){
                const auto key=omni::convert_text(info->GetString(DESC_IDENT));
                if(key.kind!=omni::ValueKind::text||std::string(key.text.data(),key.text_size)!=query.ident)continue;
                if(!match.empty())return Status::invalid_arguments;
            }else if(index<0?(id.GetDepth()!=1||id[0].id!=symbol):visible++!=index)continue;
            const auto label=omni::convert_text(info->GetString(query.index>=0?DESC_IDENT:DESC_NAME));
            path+="|";
            if(label.kind==omni::ValueKind::text&&path.size()+label.text_size<=TextValue::max_size){
                const TextValue text{std::string(label.text.data(),label.text_size)};
                if(native_call::valid_text(text))path+=text.value;
            }
            if(query.index>=0&&!description_selector::identifier(path.substr(path.find('|')+1)))path.resize(path.find('|')+1);
            if(!query.ident.empty()){match=std::move(path);continue;}
            out=TextValue{std::move(path)};return Status::ok;
        }
        if(paged){out=std::move(page.buffer);return Status::ok;}
        if(!match.empty()){out=TextValue{std::move(match)};return Status::ok;}
        out=VoidValue{};return Status::ok;
    }
    const Element* property_owner(const Scope& scope,unsigned id,Element& transient,bool reopen=false)const{
        if(const auto* e=scope.get(id))return e;
        auto* node=render.resolve(scope.document,id,reopen);
        if(!node)return nullptr;
        transient={node,nullptr,nullptr,0,id};
        return &transient;
    }
public:
    // Desktop observers retain copied primitives, full description identities
    // and scoped links. No SDK pointer or lease is retained in this snapshot.
    static bool desktop_rig_state(const Scope& scope,BaseTag* tag,std::vector<double>& out,std::size_t& budget){
        out.clear();
        if(tag->GetType()==Tweights){
            auto* mesh=tag->GetObject();
            if(!mesh||!mesh->IsInstanceOf(Opoint)||tag->GetFirstCTrack())return false;
            WeightSnapshot state;
            if(!state.collect(static_cast<CAWeightTag*>(tag),scope.document,static_cast<PointObject*>(mesh)->GetPointCount(),
                              budget,[&](const BaseObject* joint){return scope.identity(joint);}))return false;
            state.watch_values(out);
            return true;
        }
        if(tag->GetType()!=Tcaconstraint&&tag->GetType()!=Tcaik)return true;
        if(tag->GetFirstCTrack())return false;
        std::vector<ShapeValue> rows;std::vector<std::pair<Int32,unsigned>> links;
        if(!tag_values(scope,tag,rows)||!constraint_links(tag,scope.document,[&](const BaseList2D* p){return scope.identity(p);},links))return false;
        auto add=[&](double value){if(!budget||!std::isfinite(value))return false;--budget;out.push_back(value);return true;};
        auto text=[&](const std::string& value){if(!add(value.size()))return false;for(unsigned char c:value)if(!add(c))return false;return true;};
        if(!add(tag->GetType())||!add(rows.size()))return false;
        for(const auto& row:rows){
            if(!text(row.path)||!text(row.group)||!text(row.ident)||!add(row.dtype)||!add(row.values.size()))return false;
            for(double value:row.values)if(!add(value))return false;
        }
        if(!add(links.size()))return false;
        for(auto link:links)if(!add(link.first)||!add(link.second))return false;
        return true;
    }
    static bool desktop_preview_tag(BaseTag* tag){
        if(tag->GetType()==Tcaconstraint)return psr_only(tag)&&!tag->GetFirstCTrack();
        if(tag->GetType()!=Tcaik)return true;
        if(tag->GetFirstCTrack()||!tag->GetObject()||tag->GetObject()->GetType()!=Ojoint)return false;
        DescID spline,solver;spline.PushId(DescLevel(ID_CA_IK_TAG_SPLINE,DTYPE_BOOL,0));solver.PushId(DescLevel(ID_CA_IK_TAG_SOLVER,DTYPE_LONG,0));
        GeData a,b;
        return tag->GetParameter(spline,a,DESCFLAGS_GET::NONE)&&a.GetType()==DA_LONG&&!a.GetInt32()&&
            tag->GetParameter(solver,b,DESCFLAGS_GET::NONE)&&b.GetType()==DA_LONG&&
            (b.GetInt32()==ID_CA_IK_TAG_SOLVER_2D||b.GetInt32()==ID_CA_IK_TAG_SOLVER_3D);
    }
    PassOrder outputs;
    RenderResources render;
    template<class Invalidate>
    Status reorder_constraint_targets(const Scope& scope,BaseTag* tag,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(!psr_only(tag)||!tag->GetObject()||tag->GetFirstCTrack()||r.count!=5||!valid_arg<TextValue>(r.arguments[0])||
           !valid_arg<native_call::ResourceArray>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2])||std::get<Int32>(r.arguments[2])||
           !valid_arg<native_call::IndexBuffer>(r.arguments[3])||!valid_arg<native_call::RealBuffer>(r.arguments[4])||!verify(scope))return Status::invalid_arguments;
        std::vector<ShapeValue> before;std::vector<std::vector<std::size_t>> groups;
        if(!tag_values(scope,tag,before)||!target_groups(tag,before,groups)||tag_edits.size()+before.size()>256)return Status::invalid_arguments;
        const auto& resources=std::get<native_call::ResourceArray>(r.arguments[1]);
        if(resources.count!=groups.size()||resources.count>resources.ids.size())return Status::invalid_arguments;
        std::vector<unsigned> prior;
        for(std::size_t i=0;i<resources.count;++i){
            const auto id=resources.ids[i];
            if(!id||std::find(prior.begin(),prior.end(),id)!=prior.end())return Status::invalid_arguments;
            prior.push_back(id);
        }
        const auto& order=std::get<native_call::IndexBuffer>(r.arguments[3]).values;
        if(!rig_permutation(order,groups.size())||!target_prior(scope,tag,before,groups,prior,std::get<native_call::RealBuffer>(r.arguments[4])))return Status::invalid_arguments;
        return apply_target_order(scope,tag,before,groups,prior,order,&std::get<TextValue>(r.arguments[0]),out,invalidate);
    }
private:
    template<class Invalidate>
    Status apply_target_order(const Scope& scope,BaseTag* tag,const std::vector<ShapeValue>& before,
                              const std::vector<std::vector<std::size_t>>& groups,const std::vector<unsigned>& prior,
                              const std::vector<std::int32_t>& order,const TextValue* anchor,Result& out,Invalidate invalidate){
        std::vector<ShapeValue> after,expected;
        expected=before;
        std::vector<std::pair<Int32,unsigned>> links;
        if(!constraint_links(tag,scope.document,[&](const BaseList2D* p){return scope.identity(p);},links))return Status::invalid_arguments;
        std::string first;
        for(std::size_t g=0;g<groups.size();++g){
            const auto& destination=groups[g];const auto& source=groups[order[g]];
            if(destination.size()!=source.size())return Status::invalid_arguments;
            for(std::size_t i=0;i<destination.size();++i){
                const auto d=destination[i],s=source[i];
                if(before[d].dtype!=before[s].dtype||before[d].ident!=before[s].ident)return Status::invalid_arguments;
                if(before[d].dtype==DTYPE_BASELISTLINK){
                    if(g==0)first=before[d].path;
                    if(before[d].values!=std::vector<double>{double(prior[g])})return Status::invalid_arguments;
                    const auto owner=scope.identity(tag->GetObject());
                    if(prior[g]&&(!scope.permits_instance(owner,prior[g])||
                       !rig_target_hierarchy(scope.entries,owner,prior[g],false,[](const auto& e){return e.object&&e.object->GetType()==Ojoint;})))return Status::invalid_arguments;
                    DescID id;BaseContainer metadata;Int32 dtype=0;
                    if(resolve(tag,before[d].path,id,metadata,dtype)!=Lookup::found)return Status::invalid_arguments;
                    if(!rig_slot_alias(links,id[0].id,prior[g],prior[order[g]]))return Status::invalid_arguments;
                }
                expected[d].values=before[s].values;
            }
        }
        if(anchor&&first!=anchor->value)return Status::invalid_arguments;
        std::vector<std::pair<DescID,GeData>> writes;
        for(std::size_t g=0;g<groups.size();++g)for(std::size_t i=0;i<groups[g].size();++i){
            const auto d=groups[g][i],s=groups[order[g]][i];
            if(before[d].values==expected[d].values)continue;
            DescID target,source;BaseContainer meta,unused;Int32 dtype=0,source_type=0;GeData value,current;
            if(resolve(tag,before[d].path,target,meta,dtype)!=Lookup::found||resolve(tag,before[s].path,source,unused,source_type)!=Lookup::found||
               !tag->GetParameter(source,value,DESCFLAGS_GET::NONE)||!tag->GetParameter(target,current,DESCFLAGS_GET::NONE)||
               !tag->GetEnabling(target,current,DESCFLAGS_ENABLE::NONE,&meta))return Status::invalid_arguments;
            const auto* editable=meta.GetDataPointer(DESC_EDITABLE);
            if(editable&&(editable->GetType()!=DA_LONG||!editable->GetInt32()))return Status::invalid_arguments;
            writes.emplace_back(target,value);
        }
        Observation original,result;
        if(writes.empty())return anchor?Status::invalid_arguments:Status::ok;
        if(!original.collect(scope.document,scope))return Status::invalid_arguments;
        TagEdit identity;identity.owner=scope.identity(tag->GetObject());identity.type=tag->GetType();identity.name=tag->GetName();bool found=false;
        for(auto* current=tag->GetObject()->GetFirstTag();current&&identity.ordinal<1024;current=current->GetNext(),++identity.ordinal)if(current==tag){found=true;break;}
        const auto row=std::find_if(scope.entries.begin(),scope.entries.end(),[&](const auto& e){return e.id==identity.owner;});
        if(!found||row==scope.entries.end())return Status::invalid_arguments;
        const auto index=static_cast<std::size_t>(row-scope.entries.begin());
        int expressions=0;for(auto type:original.rows[index].tag_types)expressions+=type==Tcaconstraint||type==Tcaik;
        if(expressions!=1)return Status::invalid_arguments;
        invalidate();
        Scope live;
        for(const auto& write:writes){
            if(!tag->SetParameter(write.first,write.second,DESCFLAGS_SET::NONE)||!live.collect(scope.document,&scope)||
               !scope.same_members(live)||locate_tag(live,identity)!=tag)return Status::failed;
        }
        std::vector<std::pair<Int32,unsigned>> actual_links;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live)||!tag_values(live,tag,after)||after.size()!=expected.size()||
           !constraint_links(tag,scope.document,[&](const BaseList2D* p){return live.identity(p);},actual_links)||links!=actual_links)return Status::failed;
        std::vector<std::vector<std::size_t>> checked_groups;
        if(!target_groups(tag,after,checked_groups))return Status::failed;
        for(std::size_t i=0;i<after.size();++i)if(after[i].path!=expected[i].path||after[i].dtype!=expected[i].dtype||after[i].group!=expected[i].group||after[i].ident!=expected[i].ident||after[i].values!=expected[i].values)return Status::failed;
        if(!result.collect(scope.document,live))return Status::failed;
        original.rows[index].constraints=result.rows[index].constraints;
        if(!original.equal(result))return Status::failed;
        for(const auto& write:writes){
            GeData actual;
            if(!tag->GetParameter(write.first,actual,DESCFLAGS_GET::NONE)||!remember_tag(live,tag,path_for(write.first),write.first[0].dtype,actual))return Status::failed;
        }
        out=true;return Status::ok;
    }
public:
    template<class Invalidate>
    Status delete_constraint_target(const Scope& scope,BaseTag* tag,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(!psr_only(tag)||!tag->GetObject()||tag->GetFirstCTrack()||r.count!=6||
           !valid_arg<TextValue>(r.arguments[0])||std::get<TextValue>(r.arguments[0]).value!="MSG_DESCRIPTION_COMMAND"||
           !valid_arg<TextValue>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2])||std::get<Int32>(r.arguments[2])!=3||
           !valid_arg<native_call::ResourceArray>(r.arguments[3])||!valid_arg<native_call::IndexBuffer>(r.arguments[4])||
           !valid_arg<native_call::RealBuffer>(r.arguments[5])||!verify(scope))return Status::invalid_arguments;
        std::vector<ShapeValue> before;std::vector<std::vector<std::size_t>> groups;
        if(!tag_values(scope,tag,before)||!target_groups(tag,before,groups)||tag_shapes.size()>=64||tag_edits.size()+before.size()>256)return Status::invalid_arguments;
        const auto& selection=std::get<native_call::IndexBuffer>(r.arguments[4]).values;
        std::vector<std::int32_t> order;
        std::vector<unsigned> prior;
        std::vector<std::size_t> flags;
        for(const auto& group:groups)flags.push_back(std::count_if(group.begin(),group.end(),[&](auto i){return before[i].dtype==DTYPE_BOOL;}));
        if(!rig_delete_prior(std::get<native_call::ResourceArray>(r.arguments[3]),selection,flags,prior)||
           !rig_remove_order(groups.size(),selection[0],order)||
           !target_prior(scope,tag,before,groups,prior,std::get<native_call::RealBuffer>(r.arguments[5])))return Status::invalid_arguments;
        TagEdit identity;identity.owner=scope.identity(tag->GetObject());identity.type=tag->GetType();identity.name=tag->GetName();bool found=false;
        for(auto* p=tag->GetObject()->GetFirstTag();p&&identity.ordinal<1024;p=p->GetNext(),++identity.ordinal)if(p==tag){found=true;break;}
        Observation original,result;
        if(!found||!identity.owner||tag->GetDocument()!=scope.document||!original.collect(scope.document,scope))return Status::invalid_arguments;
        const auto owner=std::find_if(scope.entries.begin(),scope.entries.end(),[&](const auto& e){return e.id==identity.owner;});
        if(owner==scope.entries.end())return Status::invalid_arguments;
        const auto owner_index=static_cast<std::size_t>(owner-scope.entries.begin());int expressions=0;
        for(auto type:original.rows[owner_index].tag_types)expressions+=type==Tcaconstraint||type==Tcaik;
        if(expressions!=1)return Status::invalid_arguments;
        // Resolve only the enabled public Remove button before any mutation.
        DescID button;
        if(!psr_button(tag,true,std::get<TextValue>(r.arguments[1]).value,button))return Status::invalid_arguments;
        // Compact complete logical rows, preserving survivor order. The
        // existing reorder verifier checks every setter and all scene state.
        if(rig_permutation(order,groups.size())){
            const auto status=apply_target_order(scope,tag,before,groups,prior,order,nullptr,out,invalidate);
            if(status!=Status::ok)return status;
        }
        Scope live;
        std::vector<ShapeValue> staged,after;std::vector<std::vector<std::size_t>> staged_groups;
        std::vector<std::pair<Int32,unsigned>> expected_links,actual_links;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live)||locate_tag(live,identity)!=tag||
           !tag_values(live,tag,staged)||!target_groups(tag,staged,staged_groups)||staged_groups.size()!=groups.size()||
           !constraint_links(tag,scope.document,[&](const BaseList2D* p){return live.identity(p);},expected_links))return Status::failed;
        const auto removed=staged_groups.back();std::vector<std::string> removed_paths;
        for(auto i:removed){
            removed_paths.push_back(staged[i].path);
            if(staged[i].dtype!=DTYPE_BASELISTLINK)continue;
            DescID field;BaseContainer metadata;Int32 dtype=0;
            const auto selected=prior[selection[0]];
            if(staged[i].values!=std::vector<double>{double(selected)}||
               resolve(tag,staged[i].path,field,metadata,dtype)!=Lookup::found)return Status::failed;
            if(!rig_slot_alias(expected_links,field[0].id,selected,0u,true))return Status::failed;
        }
        DescID live_button;
        if(!psr_button(tag,true,path_for(button),live_button))return Status::failed;
        invalidate();DescriptionCommand command{};command._descId=live_button;
        if(!GeIsMainThread()||!tag->Message(MSG_DESCRIPTION_COMMAND,&command)||!live.collect(scope.document,&scope)||
           !scope.same_members(live)||locate_tag(live,identity)!=tag||!tag_values(live,tag,after)||
           !rig_removed_projection(staged,after,removed,[](const auto& a,const auto& b){return a.path==b.path&&a.dtype==b.dtype&&a.group==b.group&&a.ident==b.ident&&a.values==b.values;})||
           !constraint_links(tag,scope.document,[&](const BaseList2D* p){return live.identity(p);},actual_links)||expected_links!=actual_links||
           !result.collect(scope.document,live))return Status::failed;
        original.rows[owner_index].constraints=result.rows[owner_index].constraints;
        if(!original.equal(result))return Status::failed;
        // Removed paths must not survive in the value journal. Rebind each
        // retained row to its logical payload, including after a fresh load.
        tag_edits.erase(std::remove_if(tag_edits.begin(),tag_edits.end(),[&](const auto& edit){
            return edit.owner==identity.owner&&edit.ordinal==identity.ordinal&&
                std::find(removed_paths.begin(),removed_paths.end(),edit.path)!=removed_paths.end();}),tag_edits.end());
        std::vector<std::vector<std::size_t>> retained;
        if(!target_groups(tag,after,retained))return Status::failed;
        for(const auto& target:retained)for(auto i:target){
            DescID field;BaseContainer metadata;Int32 dtype=0;GeData actual;
            if(resolve(tag,after[i].path,field,metadata,dtype)!=Lookup::found||!tag->GetParameter(field,actual,DESCFLAGS_GET::NONE)||
               !remember_tag(live,tag,after[i].path,dtype,actual))return Status::failed;
        }
        const auto journal=std::find_if(tag_shapes.begin(),tag_shapes.end(),[&](const auto& edit){return locate_tag(live,edit.tag)==tag;});
        if(journal==tag_shapes.end())tag_shapes.push_back({identity,shape(after),{}});
        else {journal->rows=shape(after);journal->created.clear();}
        out=true;return Status::ok;
    }
    template<class Invalidate>
    Status constraint_target_action(const Scope& scope,BaseTag* tag,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(!tag||tag->GetType()!=Tcaconstraint||tag->GetFirstCTrack()||!tag->GetObject()||r.count!=3||
           !valid_arg<TextValue>(r.arguments[0])||std::get<TextValue>(r.arguments[0]).value!="MSG_DESCRIPTION_COMMAND"||
           !valid_arg<TextValue>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2])||
           (std::get<Int32>(r.arguments[2])!=1&&std::get<Int32>(r.arguments[2])!=2))return Status::invalid_arguments;
        const bool removing=std::get<Int32>(r.arguments[2])==2;
        TagEdit record;record.owner=scope.identity(tag->GetObject());record.type=tag->GetType();record.name=tag->GetName();
        if(!record.owner||tag->GetDocument()!=scope.document||tag_shapes.size()>=64)return Status::invalid_receiver;
        int expressions=0,tag_count=0;bool located=false;
        for(auto* current=tag->GetObject()->GetFirstTag();current;current=current->GetNext()){
            if(++tag_count>1024)return Status::invalid_arguments;
            if(current->GetType()==Tcaconstraint||current->GetType()==Tcaik)++expressions;
            if(current==tag)located=true;
            if(!located)++record.ordinal;
        }
        if(!located||expressions!=1||!verify(scope))return Status::invalid_arguments;
        if(!psr_only(tag))return Status::invalid_arguments;
        DescID button;
        if(!psr_button(tag,removing,std::get<TextValue>(r.arguments[1]).value,button))return Status::invalid_arguments;
        std::vector<ShapeValue> before,after;
        std::vector<std::pair<Int32,unsigned>> old_links,new_links;
        auto links=[&](auto& rows){return constraint_links(tag,scope.document,[&](const BaseList2D* p){return scope.identity(p);},rows);};
        Observation original,result;
        if(!tag_values(scope,tag,before)||!links(old_links)||!original.collect(scope.document,scope))return Status::invalid_arguments;
        const auto visible_links=std::count_if(before.begin(),before.end(),[](const auto& row){return row.dtype==DTYPE_BASELISTLINK;});
        if(visible_links<1||(!removing&&(visible_links>=32||before.size()>=512)))return Status::invalid_arguments;
        auto journal=std::find_if(tag_shapes.begin(),tag_shapes.end(),[&](const auto& entry){return locate_tag(scope,entry.tag)==tag;});
        std::vector<ShapeValue> removed,retained;
        if(removing){
            if(visible_links<2||journal==tag_shapes.end()||journal->created.empty())return Status::invalid_arguments;
            removed=journal->created.back();
            for(const auto& row:removed){
                const auto current=std::find_if(before.begin(),before.end(),[&](const auto& value){return value.path==row.path;});
                if(current==before.end()||current->dtype!=row.dtype||current->values!=row.values||current->group!=row.group||
                   std::any_of(tag_edits.begin(),tag_edits.end(),[&](const auto& e){return e.owner==record.owner&&e.ordinal==record.ordinal&&e.path==row.path;}))return Status::invalid_arguments;
            }
            for(const auto& row:before)if(std::none_of(removed.begin(),removed.end(),[&](const auto& gone){return gone.path==row.path;}))retained.push_back(row);
        }
        invalidate();DescriptionCommand command{};command._descId=button;
        if(!GeIsMainThread()||!tag->Message(MSG_DESCRIPTION_COMMAND,&command))return Status::failed;
        Scope live;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live)||locate_tag(live,record)!=tag||!tag_values(live,tag,after)||!links(new_links))return Status::failed;
        auto is_link=[](const auto& row){return row.dtype==DTYPE_BASELISTLINK;};
        if(!removing&&!appended_rig_target(before,after,is_link,[](const auto& a,const auto& b){return a.dtype==b.dtype&&a.values==b.values&&a.group==b.group;},
           [&](const auto& row){return is_link(row)?row.values==std::vector<double>{0.}:
             row.dtype==DTYPE_BOOL||row.dtype==DTYPE_LONG||row.dtype==DTYPE_REAL||row.dtype==DTYPE_VECTOR;}))return Status::failed;
        if(removing){
            if(after.size()!=retained.size())return Status::failed;
            for(std::size_t i=0;i<after.size();++i)if(after[i].path!=retained[i].path||after[i].dtype!=retained[i].dtype||after[i].values!=retained[i].values||after[i].group!=retained[i].group)return Status::failed;
            old_links.erase(std::remove_if(old_links.begin(),old_links.end(),[&](const auto& link){
                return link.second==0&&std::any_of(removed.begin(),removed.end(),[&](const auto& row){return is_link(row)&&row.path.starts_with(std::to_string(link.first)+":");});}),old_links.end());
            if(old_links!=new_links)return Status::failed;
        }
        for(const auto& link:old_links)if(std::find(new_links.begin(),new_links.end(),link)==new_links.end())return Status::failed;
        for(const auto& link:new_links)if(std::find(old_links.begin(),old_links.end(),link)==old_links.end()){
            const auto match=std::find_if(after.begin(),after.end(),[&](const auto& row){
                return is_link(row)&&row.path.starts_with(std::to_string(link.first)+":")&&
                    std::none_of(before.begin(),before.end(),[&](const auto& old){return old.path==row.path;});});
            if(link.second||match==after.end())return Status::failed;
        }
        if(!result.collect(scope.document,live))return Status::failed;
        const auto owner=std::find_if(scope.entries.begin(),scope.entries.end(),[&](const auto& e){return e.id==record.owner;});
        if(owner==scope.entries.end())return Status::failed;
        const auto index=static_cast<std::size_t>(owner-scope.entries.begin());original.rows[index].constraints=result.rows[index].constraints;
        if(!original.equal(result))return Status::failed;
        const auto wanted=shape(after);std::vector<ShapeValue> added;
        if(!removing)for(const auto& row:after)if(std::none_of(before.begin(),before.end(),[&](const auto& old){return old.path==row.path;}))added.push_back(row);
        if(journal!=tag_shapes.end()){
            journal->rows=wanted;if(removing)journal->created.pop_back();else journal->created.push_back(added);
        }else tag_shapes.push_back({record,wanted,{added}});
        out=true;return Status::ok;
    }
    template<class Invalidate>
    Status set_tag_parameter(const Scope& scope,BaseTag* tag,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(!tag||!tag->GetObject()||tag->GetFirstCTrack()||r.count!=4||!valid_arg<TextValue>(r.arguments[0])||
           !valid_arg<Int32>(r.arguments[2])||std::get<Int32>(r.arguments[2])!=0||tag_edits.size()>=256)return Status::invalid_arguments;
        DescID id;BaseContainer metadata;Int32 dtype=0;
        if(resolve(tag,std::get<TextValue>(r.arguments[0]).value,id,metadata,dtype)!=Lookup::found||id.GetDepth()!=1)return Status::invalid_arguments;
        const auto key=id[0].id;
        const bool constraint=tag->GetType()==Tcaconstraint;
        const bool ik=tag->GetType()==Tcaik;
        const bool boolean=constraint?(key==ID_CA_CONSTRAINT_TAG_PSR||key==ID_CA_CONSTRAINT_TAG_PSR_MAINTAIN||
            key==ID_CA_CONSTRAINT_TAG_LOCAL_P||key==ID_CA_CONSTRAINT_TAG_LOCAL_R||key==ID_CA_CONSTRAINT_TAG_LOCAL_S||
            key==ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_X||key==ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_Y||key==ID_CA_CONSTRAINT_TAG_PSR_CONSTRAIN_P_Z):
            ik&&(key==ID_CA_IK_TAG_ENABLE||key==ID_CA_IK_TAG_SPLINE);
        std::vector<ShapeValue> weight_before;std::vector<std::vector<std::size_t>> groups;
        bool dynamic_weight=false;
        if(constraint&&dtype==DTYPE_REAL&&key!=ID_CA_CONSTRAINT_TAG_PSR_TWEIGHT&&psr_only(tag)&&tag_values(scope,tag,weight_before)&&target_groups(tag,weight_before,groups)){
            for(const auto& group:groups)for(auto index:group)if(weight_before[index].path==path_for(id)&&weight_before[index].dtype==DTYPE_REAL)dynamic_weight=true;
        }
        const bool real=constraint?(key==ID_CA_CONSTRAINT_TAG_PSR_TWEIGHT||dynamic_weight):
            ik&&(key==ID_CA_IK_TAG_IKFK||key==ID_CA_IK_TAG_STRENGTH);
        const bool vector=constraint&&(key==ID_CA_CONSTRAINT_TAG_PSR_P_OFFSET||key==ID_CA_CONSTRAINT_TAG_PSR_R_OFFSET||key==ID_CA_CONSTRAINT_TAG_PSR_S_OFFSET);
        const bool solver=ik&&key==ID_CA_IK_TAG_SOLVER&&dtype==DTYPE_LONG;
        if(!((boolean&&dtype==DTYPE_BOOL)||(real&&dtype==DTYPE_REAL)||(vector&&dtype==DTYPE_VECTOR)||solver))return Status::invalid_arguments;
        GeData before,prior,desired;
        bool symbolic=false;
        if(solver&&valid_arg<TextValue>(r.arguments[3])){
            const auto& text=std::get<TextValue>(r.arguments[3]).value;
            const auto* cycle=metadata.GetContainerInstance(DESC_CYCLE);int selected=0;
            if(!text.starts_with("enum:")||!enum_choice(text.substr(5),tag->GetType(),key,parameter_symbols,
               [&](int value){return cycle&&cycle->GetDataPointer(value);},selected))return Status::invalid_arguments;
            desired=GeData(static_cast<Int32>(selected));symbolic=true;
            if(selected==ID_CA_IK_TAG_SOLVER_2D){
                GeData tip;
                DescID tip_id;tip_id.PushId(DescLevel(ID_CA_IK_TAG_TIP,DTYPE_BASELISTLINK,0));
                if(!tag->GetParameter(tip_id,tip,DESCFLAGS_GET::NONE)||tip.GetType()!=DA_ALIASLINK)return Status::invalid_arguments;
                const auto* end=tip.GetLink(scope.document);
                if(end&&!rig_target_hierarchy(scope.entries,scope.identity(tag->GetObject()),scope.identity(end),true,
                   [](const auto& e){return e.object&&e.object->GetType()==Ojoint;}))return Status::invalid_arguments;
            }
        }
        const auto* editable=metadata.GetDataPointer(DESC_EDITABLE);
        auto exact_prior=[&](const GeData& a,const GeData& b){
            if(a.GetType()!=b.GetType())return false;
            if(dtype==DTYPE_REAL)return a.GetType()==DA_REAL&&a.GetFloat()==b.GetFloat();
            if(dtype==DTYPE_VECTOR){
                if(a.GetType()!=DA_VECTOR)return false;
                const auto x=a.GetVector(),y=b.GetVector();return x.x==y.x&&x.y==y.y&&x.z==y.z;
            }
            return same(dtype,a,b);
        };
        if(!tag->GetParameter(id,before,DESCFLAGS_GET::NONE)||!to_data(dtype,r.arguments[1],prior,scope)||
           !(symbolic||(!solver&&to_data(dtype,r.arguments[3],desired,scope)))||!exact_prior(before,prior)||(!symbolic&&same(dtype,before,desired))||
           (real&&(desired.GetFloat()<0||desired.GetFloat()>1))||
           (editable&&(editable->GetType()!=DA_LONG||!editable->GetInt32()))||
           !tag->GetEnabling(id,before,DESCFLAGS_ENABLE::NONE,&metadata))return Status::invalid_arguments;
        TagEdit record;record.owner=scope.identity(tag->GetObject());record.type=tag->GetType();record.name=tag->GetName();
        record.path=path_for(id);record.dtype=dtype;record.value=desired;
        if(!record.owner||tag->GetDocument()!=scope.document)return Status::invalid_receiver;
        bool found=false;
        for(auto* p=tag->GetObject()->GetFirstTag();p&&record.ordinal<1024;p=p->GetNext(),++record.ordinal)
            if(p==tag){found=true;break;}
        if(!found||!verify(scope))return Status::invalid_arguments;
        Observation before_scene,after_scene;
        if(!before_scene.collect(scope.document,scope))return Status::invalid_arguments;
        invalidate();
        if(!tag->SetParameter(id,desired,DESCFLAGS_SET::NONE))return Status::failed;
        Scope live;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live)||locate_tag(live,record)!=tag)return Status::failed;
        GeData actual;
        if(!tag->GetParameter(id,actual,DESCFLAGS_GET::NONE)||!same(dtype,actual,desired)||
           !after_scene.collect(scope.document,live)||!before_scene.equal(after_scene))return Status::failed;
        if(dynamic_weight){
            std::vector<ShapeValue> after;
            std::vector<std::vector<std::size_t>> checked_groups;
            if(!tag_values(live,tag,after)||!target_groups(tag,after,checked_groups)||after.size()!=weight_before.size())return Status::failed;
            for(std::size_t i=0;i<after.size();++i)if(after[i].path!=weight_before[i].path||after[i].dtype!=weight_before[i].dtype||after[i].group!=weight_before[i].group||
                (after[i].path!=path_for(id)&&after[i].values!=weight_before[i].values))return Status::failed;
        }
        for(auto& edit:tag_edits)if(edit.owner==record.owner&&edit.ordinal==record.ordinal&&edit.path==record.path){
            edit=record;out=true;return Status::ok;
        }
        tag_edits.push_back(record);out=true;return Status::ok;
    }
    static Status read_fields(const Scope& scope,const typed_wire::Request& r,Result& out){
        const auto* e=scope.get(r.receiver);
        if(!e||!e->object)return Status::invalid_receiver;
        if(r.count!=3||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1])||
           !valid_arg<Int32>(r.arguments[2]))return Status::invalid_arguments;
        DescID id;BaseContainer metadata;Int32 dtype=0;
        const auto lookup=resolve(e->node,std::get<TextValue>(r.arguments[0]).value,id,metadata,dtype,true);
        if(lookup!=Lookup::found)return lookup==Lookup::failed?Status::failed:Status::invalid_arguments;
        GeData value;
        if(!e->node->GetParameter(id,value,DESCFLAGS_GET::NONE))return Status::failed;
        std::vector<double> field;native_call::RealBuffer page;
        if(!field_values(value,scope.document,[&](const BaseList2D* target){return scope.identity(target);},field)||
           !field_page(field,std::get<Int32>(r.arguments[1]),std::get<Int32>(r.arguments[2]),page.values))return Status::invalid_arguments;
        out=std::move(page);return Status::ok;
    }
    template<class Invalidate>
    static Status edit_field(const Scope& scope,const typed_wire::Request& r,Method method,Result& out,Invalidate invalidate){
        const auto* e=scope.get(r.receiver);
        if(!e||!e->object)return Status::invalid_receiver;
        const bool strength=method==Method::set_field_strength;
        const bool blend=method==Method::set_field_blend;
        const bool folder=method==Method::append_field_folder;
        const bool object_layer=method==Method::append_field_object_layer;
        const bool solid_layer=method==Method::append_field_solid_layer;
        const bool appending=folder||object_layer||solid_layer;
        const bool moving=method==Method::field_move_before||method==Method::field_move_after;
        const bool removing=method==Method::free_field_subtree;
        const bool nested_layer=appending&&r.count==(object_layer?5:4);
        const auto expected_count=appending?(object_layer?(nested_layer?5:4):(nested_layer?4:3)):(removing?3:(strength||blend||moving?4:5));
        if(e->object->GetFirstCTrack()||r.count!=expected_count||
           !valid_arg<TextValue>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1])||
           !valid_arg<native_call::RealBuffer>(r.arguments[2]))return Status::invalid_arguments;
        const auto index=std::get<Int32>(r.arguments[1]);
        DescID id;BaseContainer metadata;Int32 dtype=0;
        if(resolve(e->node,std::get<TextValue>(r.arguments[0]).value,id,metadata,dtype,true)!=Lookup::found)return Status::invalid_arguments;
        auto snapshot=[&](const GeData& value,std::vector<double>& rows){
            return field_values(value,scope.document,[&](const BaseList2D* target){return scope.identity(target);},rows,true);
        };
        GeData before;
        const auto* editable=metadata.GetDataPointer(DESC_EDITABLE);
        if(!e->node->GetParameter(id,before,DESCFLAGS_GET::NONE)||
           (editable&&(editable->GetType()!=DA_LONG||!editable->GetInt32()))||
           !e->node->GetEnabling(id,before,DESCFLAGS_ENABLE::NONE,&metadata))return Status::invalid_arguments;
        std::vector<double> original,actual;
        const auto& prior_tree=std::get<native_call::RealBuffer>(r.arguments[2]).values;
        if(!snapshot(before,original))return Status::failed;
        int parent=-1,target=-1;
        unsigned field_object_id=0;
        BaseObject* field_object=nullptr;
        if(nested_layer){
            if(!valid_arg<Int32>(r.arguments[3]))return Status::invalid_arguments;
            parent=std::get<Int32>(r.arguments[3]);
            if(!field_edit_prior(original,prior_tree,parent)||original[1+11*parent+3]!=FLfolder)return Status::invalid_arguments;
            int depth=0;
            for(int i=parent;i>=0;i=static_cast<int>(original[1+11*i]))++depth;
            if(depth>32)return Status::invalid_arguments;
        }
        if(object_layer){
            const auto argument=nested_layer?4:3;
            if(!valid_arg<ResourceValue>(r.arguments[argument]))return Status::invalid_arguments;
            field_object_id=std::get<ResourceValue>(r.arguments[argument]).id;
            const auto* selected=scope.get(field_object_id);
            if(!selected||!selected->object||selected->object->GetDocument()!=scope.document||
               !selected->object->IsInstanceOf(Ofield)||!scope.permits_instance(r.receiver,field_object_id))return Status::invalid_arguments;
            field_object=selected->object;
        }
        if(appending){
            if(index<0||index>=128||original.size()!=1+11*static_cast<size_t>(index)||original!=prior_tree)return Status::invalid_arguments;
        }else if(!field_edit_prior(original,prior_tree,index))return Status::invalid_arguments;
        auto expected=original;
        FIELDLAYER_CHANNELFLAG channel=FIELDLAYER_CHANNELFLAG::ENABLE;
        bool state=false;
        double next=0;
        if(strength){
            if(!valid_arg<double>(r.arguments[3]))return Status::invalid_arguments;
            next=std::get<double>(r.arguments[3]);
            if(next<0||next>1||!field_patch(expected,index,7,next))return Status::invalid_arguments;
        }else if(blend){
            if(!valid_arg<Int32>(r.arguments[3]))return Status::invalid_arguments;
            const auto code=std::get<Int32>(r.arguments[3]);
            const Int32 modes[]={ID_FIELDLAYER_BLENDINGMODE_NORMAL,ID_FIELDLAYER_BLENDINGMODE_MULTIPLY,ID_FIELDLAYER_BLENDINGMODE_ADD,
                ID_FIELDLAYER_BLENDINGMODE_SCREEN,ID_FIELDLAYER_BLENDINGMODE_OVERLAY,ID_FIELDLAYER_BLENDINGMODE_DARKEN,
                ID_FIELDLAYER_BLENDINGMODE_LIGHTEN,ID_FIELDLAYER_BLENDINGMODE_TRUESUBTRACT,ID_FIELDLAYER_BLENDINGMODE_LAYERMASK};
            if(code<0||code>=9||!field_patch(expected,index,8,modes[code]))return Status::invalid_arguments;
            next=modes[code];
        }else if(moving){
            if(!valid_arg<Int32>(r.arguments[3]))return Status::invalid_arguments;
            target=std::get<Int32>(r.arguments[3]);
            if(!field_move_projection(original,index,target,method==Method::field_move_after,expected))return Status::invalid_arguments;
        }else if(removing){
            if(!field_remove_projection(original,index,expected))return Status::invalid_arguments;
        }else if(!appending){
            if(!valid_arg<Int32>(r.arguments[3])||!valid_arg<Bool>(r.arguments[4]))return Status::invalid_arguments;
            const auto code=std::get<Int32>(r.arguments[3]);
            if(code<0||code>2)return Status::invalid_arguments;
            const FIELDLAYER_CHANNELFLAG channels[]={FIELDLAYER_CHANNELFLAG::ENABLE,FIELDLAYER_CHANNELFLAG::VALUE,FIELDLAYER_CHANNELFLAG::COLOR};
            channel=channels[code];state=std::get<Bool>(r.arguments[4]);
            const auto mask=static_cast<Int32>(channel);
            const auto prior=static_cast<Int32>(original[1+11*index+6]);
            if(!field_patch(expected,index,6,state?(prior|mask):(prior&~mask)))return Status::invalid_arguments;
        }
        GeData desired=before;
        auto* list=desired.GetCustomDataTypeWritable<FieldList>();
        auto* root=list?list->GetLayersRootWritable(appending):nullptr;
        if(!root)return Status::failed;
        auto first=[](GeListHead* h)->FieldLayer*{return h?static_cast<FieldLayer*>(h->GetFirst()):nullptr;};
        FieldLayer* layer=nullptr;
        FieldLayer* folder_parent=nullptr;
        FieldLayer* anchor=nullptr;
        if(!walk_field_tree<FieldLayer>(first(root),[&](FieldLayer* x){return first(x->GetMaskHead());},
           [&](FieldLayer* x,int i,int,int,int){
               if(i==index)layer=x;
               if(i==parent)folder_parent=x;
               if(i==target)anchor=x;
               return true;
           }))return Status::failed;
        if((!appending&&!layer)||(nested_layer&&!folder_parent)||(moving&&!anchor))return Status::failed;
        // From this point on a failed observation invalidates the owning session.
        invalidate();
        if(appending){
            auto* previous=folder_parent?folder_parent->GetDownLast():static_cast<FieldLayer*>(root->GetLast());
            auto* added=FieldLayer::Alloc(object_layer?FLfield:(solid_layer?FLsolid:FLfolder));
            if(!added)return Status::failed;
            if(list->InsertLayer(added,folder_parent,previous)==maxon::FAILED){
                FieldLayer::Free(added);return Status::failed;
            }
            if(object_layer){
                added->SetLinkedObject(FieldLayerLink(field_object));
                const auto link=added->GetLinkedObject(scope.document);
                if(link._object!=field_object||link._secondaryData.GetType()!=DA_NIL)return Status::failed;
            }
            if((folder_parent?folder_parent->GetDownLast():root->GetLast())!=added||!snapshot(desired,expected)||
               !appended_layer(original,expected,object_layer?FLfield:(solid_layer?FLsolid:FLfolder),DA_NIL,parent,field_object_id,FLfolder))return Status::failed;
        }else if(moving){
            layer->Remove();
            if(method==Method::field_move_after)layer->InsertAfter(anchor);
            else layer->InsertBefore(anchor);
            if((method==Method::field_move_after?anchor->GetNext():anchor->GetPred())!=layer)return Status::failed;
        }else if(removing){
            layer->Remove();
            FieldLayer::Free(layer);
            if(layer)return Status::failed;
        }else if(blend)layer->SetBlendingMode(static_cast<Int32>(next));
        else if(strength)layer->SetStrength(next);
        else layer->SetChannelFlag(channel,state);
        GeData unchanged;
        if(!snapshot(desired,actual)||actual!=expected||!e->node->GetParameter(id,unchanged,DESCFLAGS_GET::NONE)||
           !snapshot(unchanged,actual)||actual!=original)return Status::failed;
        if(!e->node->SetParameter(id,desired,DESCFLAGS_SET::NONE))return Status::failed;
        GeData readback;
        if(!e->node->GetParameter(id,readback,DESCFLAGS_GET::NONE)||!snapshot(readback,actual)||actual!=expected)return Status::failed;
        Scope live;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live))return Status::failed;
        out=VoidValue{};return Status::ok;
    }
    template<class Invalidate>
    Status set_constraint_target(const Scope& scope,BaseTag* tag,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(!tag||(tag->GetType()!=Tcaconstraint&&tag->GetType()!=Tcaik)||!tag->GetObject()||tag->GetFirstCTrack()||r.count!=4||
           !valid_arg<TextValue>(r.arguments[0])||!valid_arg<Int32>(r.arguments[2])||std::get<Int32>(r.arguments[2])!=0)return Status::invalid_arguments;
        const auto owner=scope.identity(tag->GetObject());
        if(!owner||tag->GetDocument()!=scope.document)return Status::invalid_receiver;
        auto target=[&](const auto& value,unsigned& id)->bool{
            if(valid_arg<native_call::NullValue>(value)){id=0;return true;}
            if(!valid_arg<ResourceValue>(value))return false;
            id=std::get<ResourceValue>(value).id;
            const auto* e=scope.get(id);
            return e&&e->object&&e->object->GetDocument()==scope.document;
        };
        unsigned prior=0,next=0;
        if(!target(r.arguments[1],prior)||!target(r.arguments[3],next)||prior==next||
           !scope.permits_instance(owner,next))return Status::invalid_arguments;
        DescID id;BaseContainer metadata;Int32 dtype=0;
        if(resolve(tag,std::get<TextValue>(r.arguments[0]).value,id,metadata,dtype)!=Lookup::found||
           dtype!=DTYPE_BASELISTLINK||id.GetDepth()!=1)return Status::invalid_arguments;
        if(tag->GetType()==Tcaik&&id[0].id!=ID_CA_IK_TAG_TIP&&id[0].id!=ID_CA_IK_TAG_TARGET&&id[0].id!=ID_CA_IK_TAG_POLE)return Status::invalid_arguments;
        bool branches=false;
        if(tag->GetType()==Tcaik&&id[0].id==ID_CA_IK_TAG_TIP){
            GeData solver;
            DescID solver_id;solver_id.PushId(DescLevel(ID_CA_IK_TAG_SOLVER,DTYPE_LONG,0));
            if(!tag->GetParameter(solver_id,solver,DESCFLAGS_GET::NONE)||solver.GetType()!=DA_LONG)return Status::invalid_arguments;
            branches=solver.GetInt32()==ID_CA_IK_TAG_SOLVER_3D;
        }
        if(!rig_target_hierarchy(scope.entries,owner,next,tag->GetType()==Tcaik&&id[0].id==ID_CA_IK_TAG_TIP,
           [](const auto& e){return e.object&&e.object->GetType()==Ojoint;},branches))return Status::invalid_arguments;
        GeData before;
        const auto* editable=metadata.GetDataPointer(DESC_EDITABLE);
        if(!tag->GetParameter(id,before,DESCFLAGS_GET::NONE)||before.GetType()!=DA_ALIASLINK||
           (editable&&(editable->GetType()!=DA_LONG||!editable->GetInt32()))||
           !tag->GetEnabling(id,before,DESCFLAGS_ENABLE::NONE,&metadata))return Status::invalid_arguments;
        const auto* old=before.GetLink(scope.document);
        if((old&&!scope.identity(old))||scope.identity(old)!=prior)return Status::invalid_arguments;
        std::vector<std::pair<Int32,unsigned>> expected,actual;
        auto snapshot=[&](auto& rows){return constraint_links(tag,scope.document,[&](const BaseList2D* p){return scope.identity(p);},rows);};
        if(!snapshot(expected))return Status::invalid_arguments;
        const auto stored=std::find_if(expected.begin(),expected.end(),[&](auto row){return row.first==id[0].id;});
        if(stored==expected.end()){
            if(prior||old||!initialize_constraint_target(expected,id[0].id,next))return Status::invalid_arguments;
        }else if(!patch_constraint_target(expected,id[0].id,prior,next))return Status::invalid_arguments;
        GeData desired;desired.SetBaseList2D(next?scope.get(next)->object:nullptr);
        invalidate();
        if(!tag->SetParameter(id,desired,DESCFLAGS_SET::NONE))return Status::failed;
        GeData readback;
        if(!tag->GetParameter(id,readback,DESCFLAGS_GET::NONE)||readback.GetType()!=DA_ALIASLINK||
           readback.GetLink(scope.document)!=(next?scope.get(next)->object:nullptr)||!snapshot(actual)||actual!=expected)return Status::failed;
        Scope live;
        if(!live.collect(scope.document,&scope)||!scope.same_members(live)||tag->GetObject()!=scope.get(owner)->object||
           tag->GetDocument()!=scope.document)return Status::failed;
        if(!remember_tag(live,tag,path_for(id),dtype,readback))return Status::failed;
        out=true;return Status::ok;
    }
    static std::string description_path(const DescID& id){return path_for(id);}
    static bool track_description(BaseList2D* node,const std::string& path,DescID& id){
        BaseContainer metadata;Int32 dtype=0;
        return resolve(node,path,id,metadata,dtype)==Lookup::found&&metadata.GetInt32(DESC_ANIMATE)!=DESC_ANIMATE_OFF;
    }
    // Implicit vector channels are not necessarily returned by GetNext.
    // Resolve the parent again and let the host complete the channel ID.
    static bool component_track(BaseList2D* node,const std::string& path,Int32 axis,DescID& complete){
        DescID parent;
        if(axis<0||axis>5||!track_description(node,path,parent)||parent.GetDepth()!=1||
           parent[0].dtype!=(axis<3?DTYPE_VECTOR:DTYPE_COLOR))return false;
        omni::DescriptionGuard guard;
        AutoAlloc<AtomArray> objects;
        if(!guard.desc||!objects||!node->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return false;
        const Int32 axes[]={VECTOR_X,VECTOR_Y,VECTOR_Z,COLOR_R,COLOR_G,COLOR_B};
        DescID requested=parent;
        requested.PushId(DescLevel(axes[axis]));
        if(!guard.desc->CheckDescID(requested,objects,&complete)||complete.GetDepth()!=2||
           complete[0].id!=parent[0].id||complete[0].dtype!=parent[0].dtype||
           complete[0].creator!=parent[0].creator||complete[1].id!=axes[axis]||
           complete[1].dtype!=DTYPE_REAL||path_for(complete).empty())return false;
        GeData value;
        return node->GetParameter(complete,value,DESCFLAGS_GET::NONE)&&value.GetType()==DA_REAL&&std::isfinite(value.GetFloat());
    }
    static bool real_track(BaseList2D* node,const DescID& id){
        DescID live;
        if(id.GetDepth()==1)return id[0].dtype==DTYPE_REAL&&track_description(node,path_for(id),live)&&live==id;
        if(id.GetDepth()!=2||(id[0].dtype!=DTYPE_VECTOR&&id[0].dtype!=DTYPE_COLOR)||id[1].dtype!=DTYPE_REAL)return false;
        DescID parent;
        parent.PushId(id[0]);
        const Int32 axis=id[0].dtype==DTYPE_COLOR?
            (id[1].id==COLOR_R?3:id[1].id==COLOR_G?4:id[1].id==COLOR_B?5:-1):
            (id[1].id==VECTOR_X?0:id[1].id==VECTOR_Y?1:id[1].id==VECTOR_Z?2:-1);
        return component_track(node,path_for(parent),axis,live)&&live==id;
    }
    static Status describe_tag(BaseTag* tag,const typed_wire::Request& r,Result& out){return describe(tag,r,out,tag->GetType()==Trigidbody||tag->GetType()==Tcaconstraint);}
    bool uses_render_node(BaseList2D* node,BaseDocument* doc)const{
        for(const auto& edit:edits)if(render.resolve(doc,edit.receiver)==node)return true;
        return false;
    }
    bool references(std::uint32_t id)const{
        for(const auto& edit:tag_shapes)if(edit.tag.owner==id)return true;
        for(const auto& edit:tag_edits)if(edit.owner==id)return true;
        for(const auto& e:edits){
            if(e.receiver==id||(id&&e.link_target==id))return true;
            for(std::size_t i=0;i<e.links.count;++i)if(id&&e.links.ids[i]==id)return true;
            if(id&&std::find(e.link_references.begin(),e.link_references.end(),id)!=e.link_references.end())return true;
        }
        return false;
    }
    bool verify(const Scope& scope)const{
        if(!outputs.verify(scope.document->GetActiveRenderData()))return false;
        for(const auto& edit:tag_shapes){
            auto* tag=locate_tag(scope,edit.tag);std::vector<ShapeValue> rows;
            if(!tag||!tag_values(scope,tag,rows)||shape(rows)!=edit.rows)return false;
        }
        for(const auto& edit:tag_edits){
            auto* tag=locate_tag(scope,edit);DescID id;BaseContainer metadata;Int32 dtype=0;GeData actual;
            if(!tag||resolve(tag,edit.path,id,metadata,dtype)!=Lookup::found||dtype!=edit.dtype||
               !tag->GetParameter(id,actual,DESCFLAGS_GET::NONE))return false;
            if(dtype==DTYPE_BASELISTLINK){
                if(actual.GetType()!=DA_ALIASLINK)return false;
                const auto* node=actual.GetLink(scope.document);
                if((node&&!scope.identity(node))||scope.identity(node)!=edit.link_target)return false;
            }else if(!same(dtype,edit.value,actual))return false;
        }
        for(const auto& edit:edits){
            Element transient;
            const auto* e=property_owner(scope,edit.receiver,transient,true);
            DescID id;
            BaseContainer metadata;
            Int32 dtype=0;
            GeData actual;
            if(!e||resolve(e->node,edit.path,id,metadata,dtype)!=Lookup::found||dtype!=edit.dtype||
               !e->node->GetParameter(id,actual,DESCFLAGS_GET::NONE))return false;
            if(dtype==DTYPE_BASELISTLINK){
                if(actual.GetType()!=DA_ALIASLINK||!e->node->GetDocument())return false;
                const auto* target=actual.GetLink(e->node->GetDocument());
                if(edit.link_target>shader_base){
                    BaseShader* shader=nullptr;
                    if(shader_position(e->node,target,shader)!=edit.link_target)return false;
                }else if(edit.link_target){const auto* expected=scope.get(edit.link_target);if(!expected||target!=expected->node)return false;}
                else if(target)return false;
            }else if(dtype==CUSTOMDATATYPE_INEXCLUDE_LIST){
                native_call::FlaggedLinks actual_links;
                if(!copy_links(actual,scope,e->node->GetDocument(),actual_links)||!native_call::same_links(edit.links,actual_links)||
                   (edit.empty_link_data&&!empty_link_data(actual)))return false;
                gedata_observation::Snapshot observed;
                if(!link_snapshot(actual,scope,e->node->GetDocument(),observed)||observed.tokens!=edit.link_snapshot||observed.references!=edit.link_references)return false;
            }else if(dtype==DTYPE_SUBCONTAINER){
                gedata_observation::Snapshot observed;
                if(!container_snapshot(actual,scope,observed)||observed.tokens!=edit.link_snapshot||
                   observed.references!=edit.link_references)return false;
            }else if(!same(dtype,edit.value,actual))return false;
        }
        return true;
    }
    Status invoke(const Scope& scope,Method method,const typed_wire::Request& r,Result& out,GraphOwner& graphs,BaseShader* shader=nullptr,BaseShader** linked_read=nullptr){
        Element transient;
        const auto* e=property_owner(scope,r.receiver,transient);
        if(!e)return Status::invalid_receiver;
        if(method==Method::description_at)return describe(e->node,r,out);
        if(method==Method::parameter_get&&r.count&&valid_arg<TextValue>(r.arguments[0])&&
           std::get<TextValue>(r.arguments[0]).value=="MULTIPASSOBJECT_TYPE")
            return multipass_parameter::read(e->node,render.resolve(scope.document,r.receiver)==e->node,r,out);
        const bool write=method==Method::parameter_set;
        const std::size_t flags=write?2:1;
        const bool patch=write&&r.count==5;
        if((!patch&&r.count!=flags+1)||!valid_arg<TextValue>(r.arguments[0])||
           !valid_arg<std::int32_t>(r.arguments[flags])||std::get<std::int32_t>(r.arguments[flags])!=0)return Status::invalid_arguments;
        const auto path=std::get<TextValue>(r.arguments[0]).value;
        DescID id;
        BaseContainer metadata;
        Int32 dtype=0;
        const auto status=resolve(e->node,path,id,metadata,dtype);
        if(status==Lookup::absent)return Status::invalid_arguments;
        if(status!=Lookup::found)return Status::failed;
        GeData before;
        if(!e->node->GetParameter(id,before,DESCFLAGS_GET::NONE))return Status::failed;
        Result copied_value;
        if(!scalar_result(dtype,before,copied_value,scope,e->node->GetDocument())){
            BaseShader* linked=nullptr;
            if(dtype!=DTYPE_BASELISTLINK||before.GetType()!=DA_ALIASLINK||
               !shader_position(e->node,before.GetLink(e->node->GetDocument()),linked))return Status::invalid_arguments;
            if(!write){
                if(!linked_read)return Status::invalid_arguments;
                *linked_read=linked;return Status::ok;
            }
        }
        if(!write){out=std::move(copied_value);return Status::ok;}
        GeData desired;
        bool empty_data=false;
        auto* document=e->node->GetDocument();
        if(!document)return Status::invalid_receiver;
        BaseShader* resolved_shader=nullptr;
        const auto position=shader_position(e->node,shader,resolved_shader);
        if(shader){
            if(!position||dtype!=DTYPE_BASELISTLINK)return Status::invalid_arguments;
            desired.SetBaseList2D(resolved_shader);
        }
        bool symbolic=false;
        if(valid_arg<TextValue>(r.arguments[1])&&std::get<TextValue>(r.arguments[1]).value.starts_with("enum:")){
            if(dtype!=DTYPE_LONG||id.GetDepth()!=1||!e->object)return Status::invalid_arguments;
            const auto* cycle=metadata.GetContainerInstance(DESC_CYCLE);
            int selected=0;
            const auto symbol=std::get<TextValue>(r.arguments[1]).value.substr(5);
            if(!enum_choice(symbol,e->node->GetType(),id[0].id,parameter_symbols,
               [&](int value){return cycle&&cycle->GetDataPointer(value);},selected))return Status::invalid_arguments;
            desired=GeData(static_cast<Int32>(selected));symbolic=true;
        }
        if(patch){
            if(dtype!=DTYPE_SUBCONTAINER||!valid_arg<native_call::IndexBuffer>(r.arguments[3])||
               !valid_arg<native_call::RealBuffer>(r.arguments[4])||
               !curve_observation::matches_container(copied_value,r.arguments[4]))return Status::invalid_arguments;
            desired=before;
            if(!patch_container(desired,scope,r.arguments[1],std::get<native_call::IndexBuffer>(r.arguments[3]).values))
                return Status::invalid_arguments;
        }
        if(e->node->GetType()==Zmultipass&&id.GetDepth()&&
           (id[0].id==MULTIPASSOBJECT_TYPE||id[0].id==MULTIPASSOBJECT_DIFFUSE||id[0].id==MULTIPASSOBJECT_SHADOW))
            return Status::invalid_arguments;
        const auto* editable=metadata.GetDataPointer(DESC_EDITABLE);
        if((editable&&(editable->GetType()!=DA_LONG||!editable->GetInt32()))||
           !e->node->GetEnabling(id,before,DESCFLAGS_ENABLE::NONE,&metadata)||
           !(patch||shader||symbolic|| (dtype==CUSTOMDATATYPE_INEXCLUDE_LIST?prepare_links(before,r.arguments[1],scope,document,desired,empty_data):to_data(dtype,r.arguments[1],desired,scope)))||
           desired.GetType()!=before.GetType()||edits.size()>=256)return Status::invalid_arguments;
        if(e->object&&e->object->GetType()!=Olight&&dtype==CUSTOMDATATYPE_INEXCLUDE_LIST){
            native_call::FlaggedLinks links;
            if(!copy_links(desired,scope,document,links))return Status::invalid_arguments;
            for(std::size_t i=0;i<links.count;++i)
                if(!scope.permits_instance(r.receiver,links.ids[i]))return Status::invalid_arguments;
        }
        if(e->object&&e->object->GetType()==Oinstance&&dtype==DTYPE_BASELISTLINK&&valid_arg<ResourceValue>(r.arguments[1])){
            const auto target=std::get<ResourceValue>(r.arguments[1]).id;
            if(!scope.permits_instance(r.receiver,target))return Status::invalid_arguments;
        }
        gedata_observation::Snapshot expected_snapshot;
        if(patch&&!container_snapshot(desired,scope,expected_snapshot))return Status::invalid_arguments;
        if(dtype==CUSTOMDATATYPE_INEXCLUDE_LIST&&!link_snapshot(desired,scope,document,expected_snapshot))return Status::invalid_arguments;
        graphs.invalidate();
        if(!e->node->SetParameter(id,desired,DESCFLAGS_SET::NONE))return Status::failed;
        // Re-resolve membership and the complete description path before
        // dereferencing the receiver after a plugin parameter callback.
        Scope live;
        if(!live.collect(document,&scope)||!scope.same_members(live))return Status::failed;
        Element refreshed;
        const auto* target=property_owner(live,r.receiver,refreshed);
        DescID current_id;
        BaseContainer current_metadata;
        Int32 current_dtype=0;
        GeData actual;
        if(!target||resolve(target->node,path,current_id,current_metadata,current_dtype)!=Lookup::found||current_dtype!=dtype||
           !target->node->GetParameter(current_id,actual,DESCFLAGS_GET::NONE))return Status::failed;
        std::uint32_t link_target=0;
        native_call::FlaggedLinks links;
        gedata_observation::Snapshot snapshot;
        if(dtype==DTYPE_BASELISTLINK){
            if(actual.GetType()!=DA_ALIASLINK)return Status::failed;
            const auto* desired_node=desired.GetLink(document);
            const auto* actual_node=actual.GetLink(document);
            if(desired_node!=actual_node)return Status::failed;
            link_target=live.identity(actual_node);
            if(shader){
                if(actual_node!=shader||shader_position(target->node,actual_node,resolved_shader)!=position)return Status::failed;
                link_target=position;
            }
            if(actual_node&&!link_target)return Status::failed;
        }else if(dtype==CUSTOMDATATYPE_INEXCLUDE_LIST){
            if(!copy_links(actual,live,document,links)||!native_call::same_links(std::get<native_call::FlaggedLinks>(r.arguments[1]),links)||
               (empty_data&&!empty_link_data(actual)))return Status::failed;
            if(!link_snapshot(actual,live,document,snapshot)||expected_snapshot.tokens!=snapshot.tokens||expected_snapshot.references!=snapshot.references)return Status::failed;
        }else if(patch){
            if(!container_snapshot(actual,live,snapshot)||snapshot.tokens!=expected_snapshot.tokens||
               snapshot.references!=expected_snapshot.references)return Status::failed;
        }else if(!same(dtype,desired,actual))return Status::failed;
        const bool linked=patch||dtype==DTYPE_BASELISTLINK||dtype==CUSTOMDATATYPE_INEXCLUDE_LIST;
        for(auto& edit:edits)if(edit.receiver==r.receiver&&edit.path==path){
            edit.value=linked?GeData():actual;edit.dtype=dtype;edit.link_target=link_target;edit.links=links;edit.empty_link_data=empty_data;edit.link_snapshot=std::move(snapshot.tokens);edit.link_references=std::move(snapshot.references);out=true;return Status::ok;
        }
        edits.push_back({r.receiver,path,linked?GeData():actual,dtype,link_target,links,empty_data,std::move(snapshot.tokens),std::move(snapshot.references)});
        out=true;return Status::ok;
    }
};
}
