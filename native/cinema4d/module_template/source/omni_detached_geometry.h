#pragma once
#include "omni_geometry_storage.h"
namespace omni::external {
// A native result can be a polygon leaf or a null hierarchy of polygon
// leaves. Observe the actual native hierarchy, not a reconstructed mesh.
// Root siblings are excluded: the root can have neighbors after insertion.
class DetachedGeometry {
    struct Row {
        std::size_t parent=0;
        Int32 type=0;
        maxon::String name;
        VectorValue pos{};
        VectorValue rot{};
        VectorValue scale{};
        VectorValue frozen_pos{};
        VectorValue frozen_rot{};
        VectorValue frozen_scale{};
        std::vector<Int32> tag_types;
        std::vector<maxon::String> tag_names;
        std::vector<double> mesh;
        std::vector<double> tags;
        std::vector<double> topology;
        bool equal(const Row& b)const{
            if(parent!=b.parent||type!=b.type||name!=b.name||tag_types!=b.tag_types||tag_names!=b.tag_names||
               !equal_vector(pos,b.pos)||!equal_vector(rot,b.rot)||!equal_vector(scale,b.scale)||
               !equal_vector(frozen_pos,b.frozen_pos)||!equal_vector(frozen_rot,b.frozen_rot)||!equal_vector(frozen_scale,b.frozen_scale)||
               mesh.size()!=b.mesh.size()||tags.size()!=b.tags.size()||topology!=b.topology)return false;
            for(std::size_t i=0;i<mesh.size();++i)if(!near(mesh[i],b.mesh[i]))return false;
            for(std::size_t i=0;i<tags.size();++i)if(!near(tags[i],b.tags[i]))return false;
            return true;
        }
    };
    std::vector<Row> rows;
    std::vector<const BaseObject*> seen;
    std::size_t budget=mesh_topology::observation_limit;
    std::size_t polygons=0;
    const char* diagnostic_=nullptr;
    bool walk(BaseObject* node,std::size_t parent,BaseDocument* doc,unsigned depth){
        diagnostic_="mesh_detached_hierarchy";
        if(!node||depth>=32||rows.size()>=256||node->GetDocument()!=doc||
           std::find(seen.begin(),seen.end(),node)!=seen.end()||node->GetFirstCTrack()||node->GetFirstShader())return false;
        seen.push_back(node);
        Row row;
        row.parent=parent;row.type=node->GetType();row.name=node->GetName();
        row.pos=copied(node->GetRelPos());row.rot=copied(node->GetRelRot());row.scale=copied(node->GetRelScale());
        row.frozen_pos=copied(node->GetFrozenPos());row.frozen_rot=copied(node->GetFrozenRot());row.frozen_scale=copied(node->GetFrozenScale());
        diagnostic_="mesh_detached_transform";
        if(!row.equal(row))return false;
        if(row.type==Opolygon){
            auto* mesh=static_cast<PolygonObject*>(node);
            diagnostic_="mesh_detached_shape";
            if(mesh->GetDown()||mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return false;
            diagnostic_="mesh_detached_tags";
            unsigned storage=0;
            for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
                const auto type=tag->GetType();
                if(row.tag_types.size()>=16||tag->GetFirstCTrack()||tag->GetFirstShader())return false;
                // Allocated polygon objects own hidden point/polygon storage
                // tags. Their contents are already copied by observe_mesh.
                // Validate their counts and uniqueness; do not admit arbitrary
                // hidden payloads or discard the storage-tag topology.
                if(type==Tpoint||type==Tpolygon){
                    const unsigned bit=type==Tpoint?1u:2u;
                    const auto expected=type==Tpoint?mesh->GetPointCount():mesh->GetPolygonCount();
                    if((storage&bit)||static_cast<const VariableTag*>(tag)->GetDataCount()!=expected)return false;
                    storage|=bit;
                }else if(type!=Tuvw&&type!=Tphong&&type!=Tvertexmap&&type!=Tnormal)return false;
                row.tag_types.push_back(tag->GetType());row.tag_names.push_back(tag->GetName());
            }
            diagnostic_="mesh_snapshot_geometry";
            if(!Observation::observe_mesh(mesh,row.mesh,budget))return false;
            diagnostic_="mesh_snapshot_tags";
            if(!Observation::observe_mesh_tags(mesh,row.tags,budget))return false;
            diagnostic_="mesh_snapshot_topology";
            if(!mesh_topology::observe(mesh,row.topology,budget))return false;
            ++polygons;
        }else if(row.type==Ospline&&depth==0){
            if(node->GetDown()||!geometry_storage::only(static_cast<SplineObject*>(node))||!Observation::observe_mesh(node,row.mesh,budget))return false;
            for(auto* tag=node->GetFirstTag();tag;tag=tag->GetNext()){
                row.tag_types.push_back(tag->GetType());row.tag_names.push_back(tag->GetName());
            }
        }else if(row.type!=Onull||node->GetFirstTag()||!node->GetDown())return false;
        rows.push_back(std::move(row));
        const auto identity=rows.size();
        BaseObject* previous=nullptr;
        for(auto* child=node->GetDown();child;child=child->GetNext()){
            if(child->GetUp()!=node||child->GetPred()!=previous||!walk(child,identity,doc,depth+1))return false;
            previous=child;
        }
        return true;
    }
public:
    void clear(){rows.clear();seen.clear();budget=mesh_topology::observation_limit;polygons=0;}
    std::size_t size()const{return rows.size();}
    const char* diagnostic()const{return diagnostic_;}
    bool capture(BaseObject* root){
        clear();
        diagnostic_="mesh_detached_hierarchy";
        const bool ok=root&&walk(root,0,root->GetDocument(),0)&&(polygons>0||root->GetType()==Ospline);
        // Pointers are traversal-local only, never stored in the lease.
        seen.clear();
        if(!ok)clear();
        else diagnostic_=nullptr;
        return ok;
    }
    bool matches(BaseObject* root)const{
        if(rows.empty())return true;
        DetachedGeometry live;
        if(!live.capture(root)||live.rows.size()!=rows.size())return false;
        for(std::size_t i=0;i<rows.size();++i)if(!rows[i].equal(live.rows[i]))return false;
        return true;
    }
};
}
