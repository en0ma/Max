#pragma once
#include "omni_triangulation_verifier.h"
namespace omni::external::modeling {
// Conservative first topology-changing tag policy. No UV pins, explicit
// Phong breaks or hidden/selected components are silently remapped.
class TaggedTriangulation {
    using UV=std::array<VectorValue,4>;
    struct Tag {
        Int32 type=0;
        maxon::String name;
        std::vector<UV> uv;
        std::array<double,4> phong{};
    };
    triangulation::Verifier verifier;
    std::vector<Tag> before;
    static bool faces(PolygonObject* mesh,std::vector<triangulation::Face>& out){
        const auto count=mesh->GetPolygonCount();
        const auto* polygons=mesh->GetPolygonR();
        if(count<1||count>8192||!polygons)return false;
        for(Int32 i=0;i<count;++i)out.push_back({polygons[i].a,polygons[i].b,polygons[i].c,polygons[i].d});
        return true;
    }
    static bool clean(PolygonObject* mesh){
        return mesh&&mesh->GetNgonCount()==0&&!mesh->GetDown()&&!mesh->GetFirstShader()&&!mesh->GetFirstCTrack()&&
            mesh->GetPointH()&&!mesh->GetPointH()->GetCount()&&mesh->GetPolygonH()&&!mesh->GetPolygonH()->GetCount()&&
            mesh->GetEdgeH()&&!mesh->GetEdgeH()->GetCount()&&mesh->GetPhongBreak()&&!mesh->GetPhongBreak()->GetCount()&&
            mesh->GetPointS()&&!mesh->GetPointS()->GetCount()&&mesh->GetPolygonS()&&!mesh->GetPolygonS()->GetCount()&&
            mesh->GetEdgeS()&&!mesh->GetEdgeS()->GetCount();
    }
    static bool capture(PolygonObject* mesh,std::vector<Tag>& out){
        std::size_t budget=262144;
        for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
            if(out.size()>=16||tag->GetFirstCTrack()||tag->GetFirstShader())return false;
            Tag row;
            row.type=tag->GetType();row.name=tag->GetName();
            if(row.type==Tuvw){
                auto* uvw=static_cast<UVWTag*>(tag);
                const auto count=uvw->GetDataCount();
                if(count!=mesh->GetPolygonCount()||count<1||12ull*count>budget||uvw->GetPinSelection().GetCount())return false;
                budget-=12ull*count;
                const auto handle=uvw->GetDataAddressR();
                if(!handle)return false;
                for(Int32 i=0;i<count;++i){
                    UVWStruct uv;
                    UVWTag::Get(handle,i,uv);
                    UV corners{copied(uv.a),copied(uv.b),copied(uv.c),copied(uv.d)};
                    for(const auto& v:corners)if(!equal_vector(v,v))return false;
                    row.uv.push_back(corners);
                }
            }else if(row.type==Tphong){
                std::size_t i=0;
                for(auto id:{PHONGTAG_PHONG_ANGLELIMIT,PHONGTAG_PHONG_ANGLE,PHONGTAG_PHONG_USEEDGES,PHONGTAG_STYLE}){
                    GeData data;DescID path;path.PushId(DescLevel(id));
                    if(!tag->GetParameter(path,data,DESCFLAGS_GET::NONE))return false;
                    if(id==PHONGTAG_PHONG_ANGLE){
                        if(data.GetType()!=DA_REAL||!std::isfinite(data.GetFloat()))return false;
                        row.phong[i++]=data.GetFloat();
                    }else{
                        if(data.GetType()!=DA_LONG)return false;
                        row.phong[i++]=data.GetInt32();
                    }
                }
            }else return false;
            out.push_back(std::move(row));
        }
        return true;
    }
public:
    bool prepare(PolygonObject* mesh){
        std::vector<triangulation::Face> original;
        return clean(mesh)&&faces(mesh,original)&&verifier.prepare(original)&&capture(mesh,before);
    }
    bool verify(PolygonObject* mesh)const{
        std::vector<triangulation::Face> triangles;
        std::vector<triangulation::Mapping> mapping;
        std::vector<Tag> after;
        if(!clean(mesh)||!faces(mesh,triangles)||!verifier.match(triangles,mapping)||!capture(mesh,after)||before.size()!=after.size())return false;
        for(std::size_t t=0;t<before.size();++t){
            const auto& a=before[t];const auto& b=after[t];
            if(a.type!=b.type||a.name!=b.name||a.phong!=b.phong)return false;
            if(a.type!=Tuvw)continue;
            if(b.uv.size()!=mapping.size())return false;
            for(std::size_t i=0;i<mapping.size();++i){
                const auto& m=mapping[i];
                if(m.face>=a.uv.size())return false;
                for(unsigned j=0;j<3;++j)if(!equal_vector(a.uv[m.face][m.corners[j]],b.uv[i][j]))return false;
                if(!equal_vector(b.uv[i][2],b.uv[i][3]))return false;
            }
        }
        return true;
    }
};
}
