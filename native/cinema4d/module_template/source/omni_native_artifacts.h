#pragma once
// Independent C++ observation for the existing isolated managed scene.
// No claim about arbitrary imported/plugin state. No Python SDK callbacks.
#include "omni_persistent_scene.h"
#include <filesystem>
#include <cmath>
#include <bit>
#include <string>
#include <vector>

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
            auto* curve=track->GetCurve();
            if(!curve)return false;
            const auto count=curve->GetKeyCount();
            if(count<0||count>241||!state.add(count))return false;
            for(Int32 k=0;k<count;++k) {
                const auto* key=curve->GetKey(k);
                if(!key||!state.add(key->GetTime().Get())||!state.add(key->GetValue()))return false;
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
inline bool save_verified(BaseDocument* doc,const fs::path& directory,std::uint32_t sequence) {
    const auto target=directory/"scene.c4d",staged=directory/"scene-staged.c4d";
    if(fs::exists(target)||fs::is_symlink(target)||fs::exists(staged)||fs::is_symlink(staged))return false;
    State before,after,original;
    if(!observe(doc,sequence,before))return false;
    const Filename path(staged.string().c_str());
    if(!SaveDocument(doc,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT))return false;
    if(!fs::is_regular_file(staged)||fs::is_symlink(staged)||!fs::file_size(staged)||fs::file_size(staged)>512ull*1024*1024)return false;
    auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
    if(!loaded)return false;
    const bool same=observe(loaded,sequence,after)&&before.equal(after);
    BaseDocument::Free(loaded);
    if(!same||!observe(doc,sequence,original)||!before.equal(original))return false;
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
