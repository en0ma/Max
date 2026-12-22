#pragma once
#include "omni_triangulation_verifier.h"
#include <map>
#include "omni_geometry_storage.h"
namespace omni::external::modeling {
// Native triangulation preserves authored state according to the same
// oriented face/corner mapping for selected and unselected polygons.
// This observer never writes UVs, pins or component selections.
class TaggedTriangulation {
    friend class TaggedGrowth;
    friend class MergeAttributes;
    friend class SurfaceTags;
    using UV=std::array<VectorValue,4>;
    struct Tag {
        Int32 type=0;
        maxon::String name;
        std::vector<UV> uv;
        std::vector<bool> pins;
        std::vector<double> weights;
        std::array<double,4> phong{};
    };
    triangulation::SelectionVerifier verifier;
    std::vector<Tag> before;
    std::vector<triangulation::Face> original;
    std::vector<bool> point_selection,point_hidden,polygon_selection,polygon_hidden,edge_selection,edge_hidden,phong_breaks;
    static bool bits(const BaseSelect* source,Int32 count,std::vector<bool>& out){
        if(!source||count<0||static_cast<std::size_t>(count)>mesh_topology::observation_limit)return false;
        out.assign(static_cast<std::size_t>(count),false);
        Int32 observed=0;
        for(Int32 i=0;i<count;++i)if(source->IsSelected(i)){out[i]=true;++observed;}
        return observed==source->GetCount();
    }
    static bool matches(const BaseSelect* source,const std::vector<bool>& expected){
        std::vector<bool> actual;
        return bits(source,static_cast<Int32>(expected.size()),actual)&&actual==expected;
    }
    static bool faces(PolygonObject* mesh,std::vector<triangulation::Face>& out){
        const auto count=mesh->GetPolygonCount();
        const auto* polygons=mesh->GetPolygonR();
        if(count<1||!polygons)return false;
        for(Int32 i=0;i<count;++i)out.push_back({polygons[i].a,polygons[i].b,polygons[i].c,polygons[i].d});
        return true;
    }
    static bool clean(PolygonObject* mesh){
        return mesh&&!mesh->GetDown()&&!mesh->GetFirstShader()&&!mesh->GetFirstCTrack();
    }
    static bool capture(PolygonObject* mesh,std::vector<Tag>& out){
        std::size_t budget=mesh_topology::observation_limit;
        unsigned storage=0;
        for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
            if(out.size()>=16||tag->GetFirstCTrack()||tag->GetFirstShader())return false;
            Tag row;
            row.type=tag->GetType();row.name=tag->GetName();
            const auto internal=geometry_storage::inspect(tag,mesh->GetPointCount(),mesh->GetPolygonCount(),storage);
            if(internal==geometry_storage::Kind::invalid)return false;
            if(internal==geometry_storage::Kind::valid){}
            else if(row.type==Tuvw){
                auto* uvw=static_cast<UVWTag*>(tag);
                const auto count=uvw->GetDataCount();
                if(count!=mesh->GetPolygonCount()||count<1||16ull*count>budget||
                   !bits(&uvw->GetPinSelection(),4*count,row.pins))return false;
                budget-=16ull*count;
                const auto handle=uvw->GetDataAddressR();
                if(!handle)return false;
                for(Int32 i=0;i<count;++i){
                    UVWStruct uv;
                    UVWTag::Get(handle,i,uv);
                    UV corners{copied(uv.a),copied(uv.b),copied(uv.c),copied(uv.d)};
                    for(const auto& v:corners)if(!equal_vector(v,v))return false;
                    row.uv.push_back(corners);
                }
            }else if(row.type==Tnormal){
                const auto* normal=static_cast<const NormalTag*>(tag);
                const auto count=normal->GetDataCount();
                if(count!=mesh->GetPolygonCount()||count<1||12ull*count>budget)return false;
                budget-=12ull*count;
                const auto handle=normal->GetDataAddressR();
                if(!handle)return false;
                for(Int32 i=0;i<count;++i){
                    NormalStruct n;
                    NormalTag::Get(handle,i,n);
                    UV corners{copied(n.a),copied(n.b),copied(n.c),copied(n.d)};
                    for(const auto& v:corners)if(!equal_vector(v,v))return false;
                    row.uv.push_back(corners);
                }
            }else if(row.type==Tvertexmap){
                const auto* weights=static_cast<const VertexMapTag*>(tag);
                const auto count=weights->GetDataCount();
                if(count!=mesh->GetPointCount()||count<1||static_cast<std::size_t>(count)>budget)return false;
                budget-=static_cast<std::size_t>(count);
                const auto* data=weights->GetDataAddressR();
                if(!data)return false;
                for(Int32 i=0;i<count;++i){
                    if(!std::isfinite(data[i]))return false;
                    row.weights.push_back(data[i]);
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
    bool prepare(PolygonObject* mesh,const std::vector<bool>& selected,bool explicit_selection){
        if(!clean(mesh)||!faces(mesh,original)||!verifier.prepare(original,selected)||!capture(mesh,before))return false;
        const auto p=mesh->GetPointCount();const auto f=mesh->GetPolygonCount();
        if(!bits(mesh->GetPointS(),p,point_selection)||!bits(mesh->GetPointH(),p,point_hidden)||
           !bits(mesh->GetPolygonS(),f,polygon_selection)||!bits(mesh->GetPolygonH(),f,polygon_hidden)||
           !bits(mesh->GetEdgeS(),4*f,edge_selection)||!bits(mesh->GetEdgeH(),4*f,edge_hidden)||
           !bits(mesh->GetPhongBreak(),4*f,phong_breaks))return false;
        if(explicit_selection)polygon_selection=selected;
        // A triangle's c-d slot is not a geometric edge.
        for(std::size_t i=0;i<original.size();++i)
            if(original[i][2]==original[i][3]&&(edge_selection[4*i+2]||edge_hidden[4*i+2]||phong_breaks[4*i+2]))return false;
        return true;
    }
    bool verify(PolygonObject* mesh)const{
        std::vector<triangulation::Face> triangles;
        std::vector<triangulation::FaceMapping> mapping;
        std::vector<Tag> after;
        if(!clean(mesh)||mesh->GetNgonCount()!=0||!faces(mesh,triangles)||!verifier.match(triangles,mapping)||!capture(mesh,after)||before.size()!=after.size())return false;
        if(!matches(mesh->GetPointS(),point_selection)||!matches(mesh->GetPointH(),point_hidden))return false;
        std::vector<bool> poly_s,poly_h,edge_s(4*mapping.size(),false),edge_h(edge_s),breaks(edge_s);
        for(std::size_t i=0;i<mapping.size();++i){
            const auto& m=mapping[i];const auto& f=original[m.face];
            poly_s.push_back(polygon_selection[m.face]);poly_h.push_back(polygon_hidden[m.face]);
            for(unsigned j=0;j<4;++j){
                const auto a=triangles[i][j],b=triangles[i][(j+1)%4];
                if(a==b)continue;
                for(unsigned k=0;k<4;++k){
                    if(f[k]!=a||f[(k+1)%4]!=b)continue;
                    edge_s[4*i+j]=edge_selection[4*m.face+k];
                    edge_h[4*i+j]=edge_hidden[4*m.face+k];
                    breaks[4*i+j]=phong_breaks[4*m.face+k];
                }
            }
        }
        if(!matches(mesh->GetPolygonS(),poly_s)||!matches(mesh->GetPolygonH(),poly_h)||
           !matches(mesh->GetEdgeS(),edge_s)||!matches(mesh->GetEdgeH(),edge_h)||!matches(mesh->GetPhongBreak(),breaks))return false;
        for(std::size_t t=0;t<before.size();++t){
            const auto& a=before[t];const auto& b=after[t];
            if(a.type!=b.type||a.name!=b.name||a.phong!=b.phong||a.weights!=b.weights)return false;
            if(a.type!=Tuvw&&a.type!=Tnormal)continue;
            if(b.uv.size()!=mapping.size())return false;
            for(std::size_t i=0;i<mapping.size();++i){
                const auto& m=mapping[i];
                if(m.face>=a.uv.size())return false;
                const bool source_tri=original[m.face][2]==original[m.face][3];
                const bool target_tri=triangles[i][2]==triangles[i][3];
                // Triangle c/d are a single logical UV corner. Compare
                // their combined pin state rather than a duplicate slot.
                for(unsigned j=0;j<(target_tri?3u:4u);++j){
                    const auto k=m.corners[j];
                    if(!equal_vector(a.uv[m.face][k],b.uv[i][j]))return false;
                    if(a.type==Tuvw){
                        const bool source_pin=a.pins[4*m.face+k]||(source_tri&&k==2&&a.pins[4*m.face+3]);
                        const bool target_pin=b.pins[4*i+j]||(target_tri&&j==2&&b.pins[4*i+3]);
                        if(source_pin!=target_pin)return false;
                    }
                }
                if(target_tri&&!equal_vector(b.uv[i][2],b.uv[i][3]))return false;
            }
        }
        return true;
    }
};
// Observe only actual native output; no topology generation or interpolation.
// Geometry-preserving corner identity is independent of face/point numbering.
class TaggedGrowth {
    using Tag=TaggedTriangulation::Tag;
    using Face=triangulation::Face;
    using Key=std::array<VectorValue,4>;
    struct CornerRow {std::size_t face;std::array<unsigned,4> corners;};
    std::vector<Tag> before;
    std::vector<VectorValue> points;
    std::vector<Face> faces;
    std::map<Key,CornerRow> source_faces;
    std::map<VectorValue,std::size_t> source_points;
    static bool point_rows(PolygonObject* mesh,std::vector<VectorValue>& out){
        const auto count=mesh->GetPointCount();
        const auto* data=mesh->GetPointR();
        if(count<3||!data)return false;
        for(Int32 i=0;i<count;++i){
            auto v=copied(data[i]);
            if(!equal_vector(v,v))return false;
            out.push_back(v);
        }
        return true;
    }
    static bool key(const Face& face,const std::vector<VectorValue>& pts,Key& result,std::array<unsigned,4>& corners){
        const unsigned n=face[2]==face[3]?3:4;
        for(unsigned i=0;i<n;++i)if(face[i]<0||static_cast<std::size_t>(face[i])>=pts.size())return false;
        for(unsigned i=0;i<n;++i)for(unsigned j=0;j<i;++j)if(pts[face[i]]==pts[face[j]])return false;
        unsigned first=0;
        for(unsigned i=1;i<n;++i)if(pts[face[i]]<pts[face[first]])first=i;
        for(unsigned i=0;i<n;++i){corners[i]=(first+i)%n;result[i]=pts[face[corners[i]]];}
        if(n==3){corners[3]=corners[2];result[3]=result[2];}
        return true;
    }
    // The operation may create/replace faces, but must not silently drop
    // authored hidden, pin, or explicit edge-break state whose translation
    // is not observable in a native growth receipt yet.
    static bool supported_state(PolygonObject* mesh,const std::vector<Tag>& tags){
        if(!mesh->GetPointH()||mesh->GetPointH()->GetCount()||
           !mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()||
           !mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()||
           !mesh->GetPhongBreak()||mesh->GetPhongBreak()->GetCount())return false;
        for(const auto& t:tags)if(std::find(t.pins.begin(),t.pins.end(),true)!=t.pins.end())return false;
        return true;
    }
public:
    bool prepare(PolygonObject* mesh){
        if(!TaggedTriangulation::clean(mesh)||!TaggedTriangulation::capture(mesh,before)||
           !supported_state(mesh,before)||!point_rows(mesh,points)||!TaggedTriangulation::faces(mesh,faces))return false;
        for(std::size_t i=0;i<points.size();++i){
            // Coincident points do not establish identity by position.
            auto inserted=source_points.emplace(points[i],i);
            if(!inserted.second)inserted.first->second=points.size();
        }
        for(std::size_t i=0;i<faces.size();++i){
            Key k;CornerRow row{i,{}};
            if(!key(faces[i],points,k,row.corners))return false;
            auto inserted=source_faces.emplace(k,row);
            if(!inserted.second)inserted.first->second.face=faces.size();
        }
        return true;
    }
    bool verify(PolygonObject* mesh)const{
        std::vector<Tag> after;
        std::vector<VectorValue> live_points;
        std::vector<Face> live_faces;
        if(!TaggedTriangulation::clean(mesh)||!TaggedTriangulation::capture(mesh,after)||
           !supported_state(mesh,after)||!point_rows(mesh,live_points)||!TaggedTriangulation::faces(mesh,live_faces)||
           before.size()!=after.size())return false;
        for(std::size_t t=0;t<before.size();++t){
            const auto& a=before[t];const auto& b=after[t];
            if(a.type!=b.type||a.name!=b.name||a.phong!=b.phong)return false;
        }
        std::map<VectorValue,std::size_t> live_counts;
        for(const auto& p:live_points)++live_counts[p];
        for(std::size_t i=0;i<live_points.size();++i){
            const auto it=source_points.find(live_points[i]);
            if(it==source_points.end()||it->second==points.size()||live_counts[live_points[i]]!=1)continue;
            for(std::size_t t=0;t<before.size();++t)
                if(before[t].type==Tvertexmap&&!near(before[t].weights[it->second],after[t].weights[i]))return false;
        }
        for(std::size_t i=0;i<live_faces.size();++i){
            Key k;std::array<unsigned,4> corners{};
            if(!key(live_faces[i],live_points,k,corners))return false;
            const auto it=source_faces.find(k);
            if(it==source_faces.end()||it->second.face==faces.size())continue;
            const auto& row=it->second;
            const auto n=live_faces[i][2]==live_faces[i][3]?3u:4u;
            for(std::size_t t=0;t<before.size();++t){
                const auto& a=before[t];const auto& b=after[t];
                if(a.type!=Tuvw&&a.type!=Tnormal)continue;
                for(unsigned j=0;j<n;++j)
                    if(!equal_vector(a.uv[row.face][row.corners[j]],b.uv[i][corners[j]]))return false;
            }
        }
        return true;
    }
};
}
