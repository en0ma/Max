#pragma once
// Independent C++ observation for the existing isolated managed scene.
// No claim about arbitrary imported/plugin state. No Python SDK callbacks.
#include "omni_persistent_scene.h"
#include <filesystem>
#include <cmath>
#include <bit>
#include <string>
#include <vector>
#include "omni_curve_observation.h"
#include "customgui_inexclude.h"
#include "omni_cinema_parameters.h"
#include "omni_gedata_observation.h"

namespace omni::native_artifacts {
namespace fs=std::filesystem;
struct State {
    std::vector<double> values;
    bool add(double v) {
        if(!std::isfinite(v)||values.size()>=262144)return false;
        values.push_back(v);return true;
    }
    bool vector(const Vector& v) {return add(v.x)&&add(v.y)&&add(v.z);}
    bool equal(const State& other) const {
        if(values.size()!=other.values.size())return false;
        for(std::size_t i=0;i<values.size();++i)
            if(std::abs(values[i]-other.values[i])>1e-7+1e-12*std::abs(values[i]))return false;
        return true;
    }
};
// Versioned snapshot of copied native values, never addresses. Used only
// with the matching SDK/binary/contract fingerprint and saved document.
inline std::string encode_state(const State& state) {
    std::string out="OBS1";
    for(double value:state.values) {
        auto bits=std::bit_cast<std::uint64_t>(value);
        for(unsigned i=0;i<8;++i)out+=static_cast<char>((bits>>(8*i))&255);
    }
    return out;
}
inline bool decode_state(const std::string& raw,State& state) {
    state.values.clear();
    if(raw.size()<12||raw.compare(0,4,"OBS1")!=0||(raw.size()-4)%8||
       (raw.size()-4)/8>262144)return false;
    for(std::size_t i=4;i<raw.size();i+=8) {
        std::uint64_t bits=0;
        for(unsigned j=0;j<8;++j)bits|=static_cast<std::uint64_t>(static_cast<unsigned char>(raw[i+j]))<<(8*j);
        if(!state.add(std::bit_cast<double>(bits)))return false;
    }
    return true;
}
inline bool observe(BaseDocument* doc,std::uint32_t sequence,State& state) {
    state.values.clear();
    if(!doc||doc->GetFps()!=24)return false;
    auto* root=doc->GetFirstObject();
    if(!root||root->GetType()!=Onull||root->GetNext()||
        root->GetName()!=maxon::String("OmniBridge Native Scene"))return false;
    SceneNodes tree;
    SceneMaterials materials;
    if(!tree.visit(root->GetDown(),0,0)||!tree.precedes(sequence)||!materials.collect(doc,sequence,tree))return false;
    if(!state.add(doc->GetTime().Get())||!state.add(static_cast<double>(tree.count))||
       !state.add(tree.identity(root->GetDown())))return false;
    std::size_t key_budget=8192;
    std::size_t data_budget=65536;
    auto resolve=[&](const BaseList2D* target){
        for(std::uint32_t id=1;id<=tree.nodes.size();++id){
            if(tree.contains(id)&&static_cast<const BaseList2D*>(tree.nodes[id-1])==target)return id;
            if(materials.find(id)&&static_cast<const BaseList2D*>(materials.find(id))==target)return id;
        }
        return std::uint32_t{0};
    };
    auto observe_data=[&](const CKey* key,std::vector<double>& tokens){
        gedata_observation::Snapshot snapshot;
        if(!gedata_observation::value(key->GetGeData(),doc,resolve,snapshot)||snapshot.tokens.size()>data_budget)return false;
        data_budget-=snapshot.tokens.size();tokens=std::move(snapshot.tokens);return true;
    };
    for(std::uint32_t id=1;id<=tree.nodes.size();++id) {
        auto* object=tree.nodes[id-1];
        if(!object)continue;
        const auto kind=scene_kind(object);
        if(!kind||!state.add(id)||!state.add(kind)||!state.add(tree.parents[id-1])||
           !state.add(tree.identity(object->GetNext()))||!state.add(tree.identity(object->GetDown()))||
           !state.vector(object->GetRelPos())||!state.vector(object->GetRelRot())||
           !state.vector(object->GetRelScale()))return false;
        for(std::uint32_t selector=1;selector<=ob_scene::scalar_selector_limit;++selector) {
            ob_scene::ScalarParameter parameter{};
            if(!ob_scene::scalar_parameter(selector,parameter)||object->GetType()!=parameter.kind)continue;
            GeData value;
            if(!object->GetParameter(DescID::Create(DescLevel(parameter.id)),value,DESCFLAGS_GET::NONE)||
               value.GetType()!=(parameter.real?DA_REAL:DA_LONG)||
               !state.add(parameter.real?static_cast<double>(value.GetFloat()):static_cast<double>(value.GetInt32())))return false;
        }
        if(kind==2) {
            GeData size,fillet;
            if(!object->GetParameter(ConstDescID(DescLevel(PRIM_CUBE_LEN)),size,DESCFLAGS_GET::NONE)||size.GetType()!=DA_VECTOR||
               !object->GetParameter(ConstDescID(DescLevel(PRIM_CUBE_DOFILLET)),fillet,DESCFLAGS_GET::NONE)||fillet.GetType()!=DA_LONG||
               !state.vector(size.GetVector())||!state.add(fillet.GetInt32()))return false;
        }
        std::uint32_t tag_count=0;
        for(auto* tag=object->GetFirstTag();tag;tag=tag->GetNext()) {
            if(++tag_count>32||!state.add(tag->GetType()))return false;
            if(tag->GetType()==Ttexture) {
                const auto target=materials.identity(static_cast<TextureTag*>(tag)->GetMaterial());
                if(!target||!state.add(target))return false;
            }
        }
        if(!state.add(-1)||!state.add(tag_count))return false;
        auto* track=object->GetFirstCTrack();
        if(track) {
            const DescID parameter=DescID::Create(DescLevel(PRIM_SPHERE_RAD,DTYPE_REAL,0));
            if(kind!=3||track!=object->FindCTrack(parameter)||track->GetNext())return false;
            curve_observation::Track observed;
            if(!curve_observation::collect(track,observed,key_budget,observe_data)||!observed.curve_present||observed.keys.size()>241||
               !state.add(observed.category)||!state.add(observed.before)||!state.add(observed.after)||
               !state.add(observed.evaluation)||!state.add(static_cast<double>(observed.keys.size())))return false;
            for(const auto& key:observed.keys) {
                if(!curve_observation::append_time(key.time,state)||!state.add(key.data_key?1:0))return false;
                if(key.data_key){
                    if(!state.add(static_cast<double>(key.data.size())))return false;
                    for(auto token:key.data)if(!state.add(token))return false;
                    continue;
                }
                if(!curve_observation::append_time(key.left,state)||
                   !curve_observation::append_time(key.right,state)||
                   !state.add(key.value)||!state.add(key.left_value)||!state.add(key.right_value)||
                   !state.add(key.interpolation))return false;
            }
        } else if(!state.add(-1))return false;
        if(kind==7||kind==8) {
            auto* points=static_cast<PointObject*>(object);
            const auto count=points->GetPointCount();
            const auto* data=points->GetPointR();
            if(count<2||count>16||!data||!state.add(count))return false;
            for(Int32 i=0;i<count;++i)if(!state.vector(data[i]))return false;
            if(kind==7) {
                auto* mesh=static_cast<PolygonObject*>(object);
                const auto faces=mesh->GetPolygonCount();
                const auto* polygons=mesh->GetPolygonR();
                if(faces<0||faces>count-2||(faces&&!polygons)||!state.add(faces))return false;
                for(Int32 i=0;i<faces;++i) {
                    const auto& p=polygons[i];
                    if(!state.add(p.a)||!state.add(p.b)||!state.add(p.c)||!state.add(p.d))return false;
                }
            }
        }
    }
    if(!state.add(-2))return false;
    for(std::uint32_t id=1;id<=materials.nodes.size();++id) {
        auto* material=materials.find(id);
        if(!material)continue;
        std::array<std::uint32_t,3> color{};
        if(!read_material_color(material,color)||!state.add(id))return false;
        for(auto v:color)if(!state.add(v))return false;
    }
    return true;
}
// A journal entry is a logical managed identity, compiled policy index and
// copied requested value. The SDK getter is invoked independently of the
// write receipt on the live document, reopened document and resumed document.
// No pointers are serialized. The checkpoint is already bound to the binary.
class DiscoveryJournal {
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
    struct Entry {std::uint32_t receiver=0;std::size_t policy=0;native_call::Result wanted;};
    std::vector<Entry> entries;
    static bool observe_entry(const SceneNodes& tree,const Entry& entry) {
        if(entry.policy>=ob_discovered::mutations.size()||!tree.contains(entry.receiver))return false;
        auto* object=tree.nodes[entry.receiver-1];
        if(!scene_kind(object)||object->GetDown()||object->GetFirstTag()||object->GetFirstCTrack())return false;
        const auto& policy=ob_discovered::mutations[entry.policy];
        ob_discovered::Receivers reader{static_cast<const BaseObject*>(object)};
        native_call::Result actual;
        return ob_discovered::invoke(policy.readback,reader,{},actual)==native_call::Status::ok&&
            discovery_owner::matches(policy,entry.wanted,actual);
    }
    static bool tree_for(BaseDocument* doc,std::uint32_t seq,SceneNodes& tree) {
        auto* root=doc?doc->GetFirstObject():nullptr;
        return root&&root->GetType()==Onull&&!root->GetNext()&&tree.visit(root->GetDown(),0,0)&&tree.precedes(seq);
    }
    static bool integer(double v,std::size_t max) {
        return std::isfinite(v)&&v>=0&&v<=static_cast<double>(max)&&std::floor(v)==v;
    }
#endif
public:
    bool verify(BaseDocument* doc,std::uint32_t seq)const {
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        if(entries.empty())return true;
        SceneNodes tree;
        if(!tree_for(doc,seq,tree))return false;
        for(const auto& entry:entries)if(!observe_entry(tree,entry))return false;
#else
        (void)doc;(void)seq;
#endif
        return true;
    }
    bool record(BaseDocument* doc,std::uint32_t seq,const std::string& raw) {
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        std::vector<std::uint8_t> bytes(raw.begin(),raw.end());
        typed_wire::Request request;
        if(!typed_wire::decode(bytes,request)||request.sequence!=seq)return false;
        const auto* policy=discovery_owner::find_mutation(ob_discovered::mutations,request.identity());
        if(!policy)return true;
        Entry entry{request.receiver,static_cast<std::size_t>(policy-ob_discovered::mutations.data()),{}};
        if(!discovery_owner::desired(*policy,request,entry.wanted))return false;
        SceneNodes tree;
        if(!tree_for(doc,seq,tree)||!observe_entry(tree,entry))return false;
        for(auto& prior:entries)if(prior.receiver==entry.receiver&&prior.policy==entry.policy) {
            prior=std::move(entry);return verify(doc,seq);
        }
        if(entries.size()>=256)return false;
        entries.push_back(std::move(entry));
        return verify(doc,seq);
#else
        (void)doc;(void)seq;(void)raw;return true;
#endif
    }
    bool append(State& state)const {
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        if(entries.empty())return true;
        if(!state.add(-3)||!state.add(static_cast<double>(entries.size())))return false;
        for(const auto& entry:entries) {
            if(!state.add(entry.receiver)||!state.add(static_cast<double>(entry.policy)))return false;
            const bool copied=std::visit([&](const auto& value) {
                using T=std::decay_t<decltype(value)>;
                if constexpr(native_call::numeric_result<T>) {
                    for(auto x:value)if(!state.add(static_cast<double>(x)))return false;
                    return true;
                } else return false;
            },entry.wanted);
            if(!copied)return false;
        }
#else
        (void)state;
#endif
        return true;
    }
    bool restore(BaseDocument* doc,std::uint32_t seq,const State& expected,const State& base) {
        if(expected.values.size()<base.values.size())return false;
        State prefix;
        prefix.values.assign(expected.values.begin(),expected.values.begin()+base.values.size());
        if(!prefix.equal(base))return false;
        std::size_t pos=base.values.size();
        if(pos==expected.values.size())return true; // earlier empty-journal snapshot
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        const auto& values=expected.values;
        if(values.size()-pos<2||values[pos++]!=-3||!integer(values[pos],256)||values[pos]==0)return false;
        const auto count=static_cast<std::size_t>(values[pos++]);
        if(!entries.empty())return false;
        for(std::size_t i=0;i<count;++i) {
            if(values.size()-pos<2||!integer(values[pos],ob_scene::scene_limit)||values[pos]==0||
               !integer(values[pos+1],ob_discovered::mutations.size())||values[pos+1]>=ob_discovered::mutations.size())return false;
            Entry entry{static_cast<std::uint32_t>(values[pos]),static_cast<std::size_t>(values[pos+1]),{}};
            pos+=2;
            const auto& policy=ob_discovered::mutations[entry.policy];
            if(values.size()-pos<policy.components)return false;
            typed_wire::Request request{};request.count=1;
            if(policy.value==discovery_owner::Value::integer&&policy.components==1) {
                const auto v=values[pos];
                if(v<INT32_MIN||v>INT32_MAX||std::floor(v)!=v)return false;
                request.arguments[0]=static_cast<std::int32_t>(v);
            } else if(policy.value==discovery_owner::Value::real&&policy.components==1)request.arguments[0]=values[pos];
            else if(policy.value==discovery_owner::Value::real&&policy.components==3) {
                native_call::VectorValue v{};std::copy_n(values.begin()+pos,v.size(),v.begin());request.arguments[0]=v;
            } else if(policy.value==discovery_owner::Value::real&&policy.components==12) {
                native_call::MatrixValue v{};std::copy_n(values.begin()+pos,v.size(),v.begin());request.arguments[0]=v;
            } else return false;
            if(!discovery_owner::desired(policy,request,entry.wanted))return false;
            for(const auto& prior:entries)if(prior.receiver==entry.receiver&&prior.policy==entry.policy)return false;
            entries.push_back(std::move(entry));pos+=policy.components;
        }
        return pos==values.size()&&verify(doc,seq);
#else
        (void)doc;(void)seq;return false;
#endif
    }
};
inline bool observe_with_journal(BaseDocument* doc,std::uint32_t sequence,State& state,const DiscoveryJournal& journal) {
    return observe(doc,sequence,state)&&journal.verify(doc,sequence)&&journal.append(state);
}
inline bool save_verified(BaseDocument* doc,const fs::path& directory,std::uint32_t sequence,const DiscoveryJournal& journal={}) {
    const auto target=directory/"scene.c4d",staged=directory/"scene-staged.c4d";
    if(fs::exists(target)||fs::is_symlink(target)||fs::exists(staged)||fs::is_symlink(staged))return false;
    State before,after,original;
    if(!observe_with_journal(doc,sequence,before,journal))return false;
    const Filename path(staged.string().c_str());
    if(!SaveDocument(doc,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT))return false;
    if(!fs::is_regular_file(staged)||fs::is_symlink(staged)||!fs::file_size(staged)||fs::file_size(staged)>512ull*1024*1024)return false;
    auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
    if(!loaded)return false;
    const bool same=observe_with_journal(loaded,sequence,after,journal)&&before.equal(after);
    BaseDocument::Free(loaded);
    if(!same||!observe_with_journal(doc,sequence,original,journal)||!before.equal(original))return false;
    fs::rename(staged,target);
    return true;
}
inline bool preview_verified(BaseDocument* doc,const fs::path& directory,std::uint32_t seq,
                             std::uint32_t camera_id,std::uint32_t width,std::uint32_t height) {
    if(width<64||width>256||height<64||height>256)return false;
    auto* root=doc->GetFirstObject();
    SceneNodes tree;
    State before,after;
    if(!root||!tree.visit(root->GetDown(),0,0)||!tree.contains(camera_id)||!observe(doc,seq,before))return false;
    auto* camera=tree.nodes[camera_id-1];
    if(camera->GetType()!=Ocamera)return false;
    auto* draw=doc->GetRenderBaseDraw();
    auto* data=doc->GetActiveRenderData();
    if(!draw||!data)return false;
    auto* prior=draw->GetSceneCamera(doc);
    BaseContainer settings=data->GetDataInstanceRef();
    settings.SetInt32(RDATA_RENDERENGINE,RDATA_RENDERENGINE_STANDARD);
    settings.SetFloat(RDATA_XRES,width);
    settings.SetFloat(RDATA_YRES,height);
    settings.SetInt32(RDATA_FRAMESEQUENCE,RDATA_FRAMESEQUENCE_CURRENTFRAME);
    settings.SetBool(RDATA_SAVEIMAGE,false);
    settings.SetBool(RDATA_MULTIPASS_ENABLE,false);
    AutoAlloc<BaseBitmap> bitmap;
    if(!bitmap||bitmap->Init(static_cast<Int32>(width),static_cast<Int32>(height),24)!=IMAGERESULT::OK)return false;
    draw->SetSceneCamera(camera);
    const bool selected=draw->GetSceneCamera(doc)==camera;
    const bool rendered=selected&&RenderDocument(doc,settings,nullptr,nullptr,bitmap,RENDERFLAGS::EXTERNAL,nullptr)==RENDERRESULT::OK;
    draw->SetSceneCamera(prior);
    if(!rendered||draw->GetSceneCamera(doc)!=prior||!observe(doc,seq,after)||!before.equal(after))return false;
    const auto target=directory/(std::to_string(seq)+".png"),staged=directory/(std::to_string(seq)+"-staged.png");
    if(fs::exists(target)||fs::is_symlink(target)||fs::exists(staged)||fs::is_symlink(staged))return false;
    const Filename path(staged.string().c_str());
    if(bitmap->Save(path,FILTER_PNG,nullptr,SAVEBIT::NONE)!=IMAGERESULT::OK)return false;
    if(!fs::is_regular_file(staged)||fs::is_symlink(staged)||!fs::file_size(staged)||fs::file_size(staged)>1048576)return false;
    AutoAlloc<BaseBitmap> decoded;
    if(!decoded||decoded->Init(path)!=IMAGERESULT::OK||
       decoded->GetBw()!=static_cast<Int32>(width)||decoded->GetBh()!=static_cast<Int32>(height))return false;
    UInt16 r=0,g=0,b=0;
    decoded->GetPixel(0,0,&r,&g,&b);
    bool distinct=false;
    for(Int32 y=0;y<static_cast<Int32>(height)&&!distinct;++y)
        for(Int32 x=0;x<static_cast<Int32>(width);++x) {
            UInt16 rr=0,gg=0,bb=0;decoded->GetPixel(x,y,&rr,&gg,&bb);
            if(r!=rr||g!=gg||b!=bb){distinct=true;break;}
        }
    if(!distinct)return false;
    fs::rename(staged,target);
    return true;
}
}
