#pragma once
#include "omni_tagged_triangulation.h"
#if __has_include("description/ttexture.h")
#include "description/ttexture.h"
#else
#include "c4d_objects/description/ttexture.h"
#endif
namespace omni::external::modeling {
class TextureProjection {
    Int32 type=0;
    Vector transform[3];
public:
    bool prepare(const typed_wire::Request& r){
        if(r.count!=4||!valid_arg<TextValue>(r.arguments[0]))return false;
        const auto& symbol=std::get<TextValue>(r.arguments[0]).value;
        if(symbol=="TEXTURETAG_PROJECTION_FLAT")type=TEXTURETAG_PROJECTION_FLAT;
        else if(symbol=="TEXTURETAG_PROJECTION_CUBIC")type=TEXTURETAG_PROJECTION_CUBIC;
        else if(symbol=="TEXTURETAG_PROJECTION_CYLINDRICAL")type=TEXTURETAG_PROJECTION_CYLINDRICAL;
        else if(symbol=="TEXTURETAG_PROJECTION_SPHERICAL")type=TEXTURETAG_PROJECTION_SPHERICAL;
        else return false;
        for(unsigned i=0;i<3;++i){
            if(!valid_arg<VectorValue>(r.arguments[i+1]))return false;
            const auto& v=std::get<VectorValue>(r.arguments[i+1]);
            for(auto x:v)if(!std::isfinite(x)||std::abs(x)>1e7||(i==2&&x<1e-6))return false;
            transform[i]=Vector(v[0],v[1],v[2]);
        }
        return true;
    }
    bool apply(PolygonObject* mesh)const{
        OwnedResource<TextureTag,TextureTag::Free> texture(TextureTag::Alloc());
        DescID id;id.PushId(DescLevel(TEXTURETAG_PROJECTION));
        if(!texture||!texture.get()->SetParameter(id,GeData(type),DESCFLAGS_SET::NONE))return false;
        texture.get()->SetPos(transform[0]);
        texture.get()->SetRot(transform[1]);
        texture.get()->SetScale(transform[2]);
        const auto matrix=mesh->GetMg();
        OwnedResource<UVWTag,UVWTag::Free> projected(GenerateUVW(mesh,matrix,texture.get(),matrix,nullptr));
        if(!projected||projected.get()->GetDataCount()!=mesh->GetPolygonCount())return false;
        auto* current=static_cast<UVWTag*>(mesh->GetTag(Tuvw));
        if(current){
            const auto src=projected.get()->GetDataAddressR();
            const auto dst=current->GetDataAddressW();
            if(!src||!dst)return false;
            for(Int32 i=0;i<mesh->GetPolygonCount();++i)UVWTag::Copy(dst,i,src,i);
        }else{
            auto* tag=projected.release();
            mesh->InsertTag(tag);
            if(tag->GetObject()!=mesh)return false;
        }
        mesh->Message(MSG_UPDATE);
        return true;
    }
};

// Disconnect and Reverse Normals retain polygon slots. UV operations retain
// geometry as well. Track each authored value by its original corner/point.
class SurfaceTags {
    using Capture=TaggedTriangulation;
    using Tag=Capture::Tag;
    std::vector<Tag> tags;
    std::vector<triangulation::Face> faces;
    std::vector<bool> selected;
    bool create=false;
    Post post=Post::uv;
    bool flip=false;
    static bool has_area(const Capture::UV& uv,unsigned n){
        double area=0;
        for(unsigned j=0;j<n;++j){
            const auto& p=uv[j];
            const auto& q=uv[(j+1)%n];
            area+=p[0]*q[1]-p[1]*q[0];
        }
        return std::isfinite(area)&&std::abs(area)>1e-14;
    }
public:
    template<class Selected>
    bool prepare(PolygonObject* mesh,const Command& command,const BaseContainer& options,Selected active){
        post=command.post;
        flip=post==Post::reverse_normals&&options.GetBool(MDATA_REVERSENORMALS_USERNORMALS);
        if(!Capture::capture(mesh,tags)||!Capture::faces(mesh,faces))return false;
        for(Int32 i=0;i<mesh->GetPolygonCount();++i)selected.push_back(active(i));
        if(post!=Post::uv)return true;
        unsigned uv_count=0;
        for(const auto& t:tags)if(t.type==Tuvw){
            if(++uv_count>1||std::find(t.pins.begin(),t.pins.end(),true)!=t.pins.end())return false;
        }
        create=uv_count==0;
        return !create||((command.id==MCOMMAND_AUTOMATICUV||command.name=="GenerateUVW")&&tags.size()<16&&
            faces.size()<=mesh_topology::observation_limit/16);
    }
    bool initialize(PolygonObject* mesh)const{
        if(!create)return true;
        auto* tag=UVWTag::Alloc(mesh->GetPolygonCount());
        if(!tag)return false;
        mesh->InsertTag(tag);
        return mesh->GetFirstTag()==tag&&tag->GetObject()==mesh;
    }
    bool verify(PolygonObject* mesh)const{
        std::vector<Tag> live;
        std::vector<triangulation::Face> current;
        if(!Capture::capture(mesh,live)||!Capture::faces(mesh,current)||current.size()!=faces.size()||
           live.size()!=tags.size()+static_cast<unsigned>(create))return false;
        bool changed=create;
        std::size_t prior=0;
        for(const auto& t:live){
            const bool added=create&&t.type==Tuvw;
            if(!added&&prior>=tags.size())return false;
            const auto& old=added?t:tags[prior++];
            if(old.type!=t.type||old.name!=t.name||old.phong!=t.phong)return false;
            if(t.type==Tphong)continue;
            if(post==Post::uv&&t.type==Tuvw&&std::find(t.pins.begin(),t.pins.end(),true)!=t.pins.end())return false;
            if(t.type==Tvertexmap&&post!=Post::disconnect){
                if(old.weights!=t.weights)return false;
                continue;
            }
            for(std::size_t i=0;i<current.size();++i){
                const auto n=faces[i][2]==faces[i][3]?3u:4u;
                if(post==Post::uv&&t.type==Tuvw&&selected[i]&&!has_area(t.uv[i],n))return false;
                for(unsigned j=0;j<4;++j){
                    auto k=j;
                    if(post==Post::reverse_normals&&j<n){
                        const auto it=std::find(faces[i].begin(),faces[i].begin()+n,current[i][j]);
                        if(it==faces[i].begin()+n)return false;
                        k=static_cast<unsigned>(it-faces[i].begin());
                    }
                    if(t.type==Tvertexmap){
                        if(old.weights[faces[i][k]]!=t.weights[current[i][j]])return false;
                        continue;
                    }
                    if(t.type==Tuvw&&old.pins[4*i+k]!=t.pins[4*i+j])return false;
                    if(j==n&&post==Post::reverse_normals)continue;
                    auto expected=old.uv[i][k];
                    if(flip&&selected[i]&&t.type==Tnormal)for(auto& x:expected)x=-x;
                    if(!equal_vector(expected,t.uv[i][j])){
                        if(post!=Post::uv||!selected[i]||t.type!=Tuvw)return false;
                        if(j<n)changed=true;
                    }
                }
            }
        }
        return prior==tags.size()&&(post!=Post::uv||changed);
    }
};
}
