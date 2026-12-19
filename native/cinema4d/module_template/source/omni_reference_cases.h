#pragma once
#include "omni_reference_values.h"
#include <chrono>

namespace omni::external::reference {
inline bool seed(ModelingCommandData& data,std::initializer_list<Int32> indices){
    if(data.op->GetType()!=Opolygon)return false;
    auto* mesh=static_cast<PolygonObject*>(data.op);
    if(data.mode==MODELINGCOMMANDMODE::EDGESELECTION){
        Neighbor adjacency;
        if(mesh->GetPolygonCount()!=9||!adjacency.Init(mesh->GetPointCount(),mesh->GetPolygonR(),9,nullptr))return false;
        OwnedResource<BaseSelect,BaseSelect::Free> edges(BaseSelect::Alloc());
        if(!edges)return false;
        for(auto i:indices){
            const auto* info=adjacency.GetPolyInfo(i/4);
            if(!info||!edges.get()->Select(info->edge[i%4]))return false;
        }
        return mesh->SetSelectedEdges(&adjacency,edges.get(),EDGESELECTIONTYPE::SELECTION);
    }
    auto* target=data.mode==MODELINGCOMMANDMODE::POINTSELECTION?mesh->GetWritablePointS():mesh->GetWritablePolygonS();
    if(!target)return false;
    target->DeselectAll();
    for(auto i:indices)if(!target->Select(i))return false;
    return true;
}

// Pinned native inputs. Never derive these settings from the wire request.
inline bool configure(const std::string& label,Int32& id,ModelingCommandData& data,BaseContainer& bc){
    if(label=="spline_lineup_selected"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_LINEUP;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1)&&selection->Select(2)&&selection->Select(3);
    }
    if(label=="spline_lineup"){id=MCOMMAND_SPLINE_LINEUP;return data.op->GetType()==Ospline;}
    if(label=="spline_equallength_selected"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_EQUALLENGTH;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1);
    }
    if(label=="spline_equallength"){id=MCOMMAND_SPLINE_EQUALLENGTH;return data.op->GetType()==Ospline;}
    if(label=="spline_equaldirection_selected"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_EQUALDIRECTION;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1);
    }
    if(label=="spline_equaldirection"){id=MCOMMAND_SPLINE_EQUALDIRECTION;return data.op->GetType()==Ospline;}
    if(label=="spline_softinterpolation"){id=MCOMMAND_SPLINE_SOFTINTERPOLATION;return data.op->GetType()==Ospline;}
    if(label=="spline_reorder"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_REORDER;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(2);
    }
    if(label=="spline_breaksegment"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_BREAKSEGMENT;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1);
    }
    if(label=="spline_joinsegment"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_JOINSEGMENT;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1)&&selection->Select(2);
    }
    if(label=="spline_addpoint"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_ADDPOINT;
        bc.SetInt32(MDATA_SPLINE_ADDPOINTSEGMENT,0);
        bc.SetFloat(MDATA_SPLINE_ADDPOINTPOSITION,0.5);
        bc.SetBool(MDATA_SPLINE_ADDPOINTSELECT,false);
        return true;
    }
    if(label=="spline_reverse"){id=MCOMMAND_SPLINE_REVERSE;return data.op->GetType()==Ospline;}
    if(label=="spline_moveup"){id=MCOMMAND_SPLINE_MOVEUP;return data.op->GetType()==Ospline;}
    if(label=="spline_movedown"){id=MCOMMAND_SPLINE_MOVEDOWN;return data.op->GetType()==Ospline;}
    if(label=="spline_hardinterpolation_selected"){
        if(data.op->GetType()!=Ospline)return false;
        id=MCOMMAND_SPLINE_HARDINTERPOLATION;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        auto* selection=static_cast<SplineObject*>(data.op)->GetWritablePointS();
        return selection&&selection->Select(1);
    }
    if(label=="spline_hardinterpolation"){id=MCOMMAND_SPLINE_HARDINTERPOLATION;return data.op->GetType()==Ospline;}
    if(label=="inner"){
        id=ID_MODELING_EXTRUDE_INNER_TOOL;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        if(!seed(data,{4}))return false;
        bc.SetFloat(MDATA_EXTRUDEINNER_OFFSET,8.0);
        bc.SetFloat(MDATA_EXTRUDEINNER_VARIANCE,0);
        bc.SetInt32(MDATA_EXTRUDEINNER_SUBDIVISION,2);
        bc.SetBool(MDATA_EXTRUDEINNER_CREATENGONS,false);
        bc.SetBool(MDATA_EXTRUDEINNER_PRESERVEGROUPS,true);
        bc.SetFloat(MDATA_EXTRUDEINNER_ANGLE,3.141592653589793);
        return true;
    }
    if(label=="bevel"){
        id=ID_XBEVELTOOL;
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        if(!seed(data,{16}))return false;
        bc.SetInt32(MDATA_BEVEL_MASTER_MODE,MDATA_BEVEL_MASTER_MODE_CHAMFER);
        bc.SetInt32(MDATA_BEVEL_OFFSET_MODE,MDATA_BEVEL_OFFSET_MODE_FIXED);
        bc.SetFloat(MDATA_BEVEL_RADIUS,5.0);
        bc.SetFloat(MDATA_BEVEL_SUB,2.0);
        bc.SetFloat(MDATA_BEVEL_DEPTH,1.0);
        bc.SetBool(MDATA_BEVEL_LIMIT,true);
        bc.SetFloat(MDATA_BEVEL_EXTRUSION,0);
        bc.SetFloat(MDATA_BEVEL_POLY_ANGLE,3.141592653589793);
        bc.SetBool(MDATA_BEVEL_GROUP,false);
        bc.SetInt32(MDATA_BEVEL_SHAPING_MODE,MDATA_BEVEL_SHAPING_MODE_ROUND);
        bc.SetFloat(MDATA_BEVEL_SHAPING_TENSION,0);
        bc.SetInt32(MDATA_BEVEL_MITERING,MDATA_BEVEL_MITERING_DEFAULT);
        bc.SetInt32(MDATA_BEVEL_CORNER_ENDING,MDATA_BEVEL_CORNER_ENDING_DEFAULT);
        bc.SetInt32(MDATA_BEVEL_PROUNDING_TYPE,MDATA_BEVEL_PROUNDING_TYPE_FLAT);
        bc.SetBool(MDATA_BEVEL_CORNER_NGON,false);
        bc.SetBool(MDATA_BEVEL_ROUNDING_NGON,false);
        bc.SetBool(MDATA_BEVEL_SELECTION_PHONG_BREAK,false);
        bc.SetBool(MDATA_BEVEL_SELECTION_PHONG_BREAK_M,false);
        return true;
    }
    if(label=="edge_cut"){
        id=ID_MODELING_EDGECUT_TOOL;
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        if(!seed(data,{16,18}))return false;
        bc.SetFloat(MDATA_EDGECUT_OFFSET,0.5);
        bc.SetFloat(MDATA_EDGECUT_SCALE,1.0);
        bc.SetFloat(MDATA_EDGECUT_SUBDIV,2.0);
        bc.SetBool(MDATA_EDGECUT_CREATENGONS,false);
        bc.SetInt32(MDATA_EDGECUT_NGONMODE,MDATA_EDGECUT_NGONMODE_NONE);
        return true;
    }
    if(label=="break_phong"||label=="clear_phong"||label=="select_phong"){
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        id=label=="break_phong"?MCOMMAND_BREAKPHONG:label=="clear_phong"?MCOMMAND_UNBREAKPHONG:MCOMMAND_PHONGTOSELECTION;
        if(label=="select_phong")return seed(data,{});
        return seed(data,{16});
    }
    if(label=="hide"){
        id=MCOMMAND_HIDESELECTED;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        return seed(data,{4});
    }
    if(label=="isolate"){
        id=MCOMMAND_HIDEUNSELECTED;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        return seed(data,{4});
    }
    if(label=="invert_hidden"){
        id=MCOMMAND_HIDEINVERT;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        return true;
    }
    if(label=="reveal"){
        id=MCOMMAND_UNHIDE;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        return true;
    }
    if(label=="point_ring"){
        id=MCOMMAND_SELECTADJACENT;data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        return seed(data,{5});
    }
    if(label=="mirror_points"){
        id=MCOMMAND_MIRRORSELECTION;data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        bc.SetInt32(MDATA_MIRRORSELECTION_MODE,0);bc.SetInt32(MDATA_MIRRORSELECTION_SPACE,0);
        bc.SetInt32(MDATA_MIRRORSELECTION_PLANE,0);bc.SetFloat(MDATA_MIRRORSELECTION_TOLERANCE,0.01);
        return seed(data,{4});
    }
    if(label=="to_points"){
        id=MCOMMAND_SELECTPOLYTOPOINT;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        return seed(data,{4});
    }
    if(label=="convert_faces"){
        id=MCOMMAND_CONVERTSELECTION;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        bc.SetInt32(MDATA_CONVERTSELECTION_LEFT,0);
        bc.SetInt32(MDATA_CONVERTSELECTION_RIGHT,2);
        bc.SetBool(MDATA_CONVERTSELECTION_TOLERANT,false);
        return seed(data,{5,6,9,10});
    }
    if(label=="to_faces"){
        id=MCOMMAND_SELECTPOINTTOPOLY;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        return seed(data,{5,6,9,10});
    }
    if(label=="loop"){
        id=ID_MODELING_LOOP_TOOL;
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        if(!seed(data,{16}))return false;
        bc.SetBool(MDATA_LOOP_SEL_STOP_AT_SELECTIONS,false);
        bc.SetBool(MDATA_LOOP_SEL_STOP_AT_NON_QUADS,false);
        bc.SetBool(MDATA_LOOP_SEL_STOP_AT_POLES,false);
        bc.SetInt32(MDATA_LOOP_FIRST_VERTEX,5);
        bc.SetInt32(MDATA_LOOP_SECOND_VERTEX,6);
        bc.SetInt32(MDATA_LOOP_POLYGON_INDEX,4);
        bc.SetInt32(MDATA_LOOP_SELECTION_TYPE,SELECTION_NEW);
        bc.SetLink(MDATA_LOOP_SEL_POLYGON_OBJECT,data.op);
        return true;
    }
    if(label=="ring"){
        id=ID_MODELING_RING_TOOL;
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        if(!seed(data,{16}))return false;
        bc.SetBool(MDATA_RING_SEL_STOP_AT_SELECTIONS,false);
        bc.SetBool(MDATA_RING_SEL_STOP_AT_NON_QUADS,false);
        bc.SetBool(MDATA_RING_SEL_STOP_AT_POLES,false);
        bc.SetInt32(MDATA_RING_FIRST_VERTEX,5);
        bc.SetInt32(MDATA_RING_SECOND_VERTEX,6);
        bc.SetInt32(MDATA_RING_POLYGON_INDEX,4);
        bc.SetInt32(MDATA_RING_SELECTION_TYPE,SELECTION_NEW);
        bc.SetLink(MDATA_RING_SEL_POLYGON_OBJECT,data.op);
        return true;
    }
    if(label=="center_weld"){
        id=ID_MODELING_WELD_TOOL;
        data.mode=MODELINGCOMMANDMODE::POINTSELECTION;
        if(!seed(data,{5,6}))return false;
        bc.SetBool(MDATA_WELD_TOPOINT,false);
        bc.SetBool(MDATA_WELD_VISIBLE,false);
        return true;
    }
    if(label=="split"){
        id=MCOMMAND_SPLIT;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        if(!seed(data,{4}))return false;
        bc.SetBool(MDATA_SPLIT_KEEPPOLYGONS,true);
        return true;
    }
    if(label=="join"){
        id=MCOMMAND_JOIN;
        bc.SetBool(MDATA_JOIN_MERGE_SELTAGS,false);
        return true;
    }
    if(label=="bridge"){
        id=ID_MODELING_BRIDGE_TOOL;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        if(!seed(data,{0,1}))return false;
        bc.SetInt32(MDATA_BRIDGE_SUBDIVISION,2);
        bc.SetBool(MDATA_BRIDGE_KEEP_POLYGONS,true);
        bc.SetBool(MDATA_BRIDGE_RESTRICT,false);
        bc.SetBool(MDATA_BRIDGE_USE_SMART_BRIDGE,false);
        bc.SetBool(MDATA_BRIDGE_REVERSE,false);
        bc.SetInt32(MDATA_BRIDGE_SPIN_STEPS,0);
        bc.SetLink(MDATA_BRIDGE_OBJINDEX1,data.op);
        bc.SetInt32(MDATA_BRIDGE_ELEMENT1,0);
        bc.SetLink(MDATA_BRIDGE_OBJINDEX2,data.op);
        bc.SetInt32(MDATA_BRIDGE_ELEMENT2,1);
        return true;
    }
    if(label=="align"){
        id=MCOMMAND_ALIGNNORMALS;
        bc.SetBool(MDATA_ALIGNNORMALS_USERNORMALS,false);
        return true;
    }
    if(label=="optimize"){
        id=MCOMMAND_OPTIMIZE;
        bc.SetFloat(MDATA_OPTIMIZE_TOLERANCE,0);
        bc.SetBool(MDATA_OPTIMIZE_POINTS,false);
        bc.SetBool(MDATA_OPTIMIZE_POLYGONS,false);
        bc.SetBool(MDATA_OPTIMIZE_UNUSEDPOINTS,true);
        return true;
    }
    if(label=="knife"){
        id=MCOMMAND_KNIFE;
        bc.SetVector(MDATA_KNIFE_P1,Vector(125.0,-20.0,0.0));
        bc.SetVector(MDATA_KNIFE_V1,Vector(0.0,0.0,1.0));
        bc.SetVector(MDATA_KNIFE_P2,Vector(125.0,320.0,0.0));
        bc.SetVector(MDATA_KNIFE_V2,Vector(0.0,0.0,1.0));
        bc.SetFloat(MDATA_KNIFE_ANGLE,0);
        return true;
    }
    if(label=="plane"){
        id=ID_MODELING_KNIFE_PLANE;
        bc.SetInt32(MDATA_KNIFEPLANE_MODE,MDATA_KNIFEPLANE_MODE_ALL);
        bc.SetInt32(MDATA_KNIFEPLANE_PLANE_MODE,MDATA_KNIFEPLANE_PLANE_MODE_LOCAL);
        bc.SetInt32(MDATA_KNIFEPLANE_PLANE,MDATA_KNIFEPLANE_PLANE_YZ);
        bc.SetVector(MDATA_KNIFEPLANE_PIVOT_POSITION,Vector(0.0,0.0,0.0));
        bc.SetVector(MDATA_KNIFEPLANE_PIVOT_ROTATION,Vector(0.0,0.0,0.0));
        bc.SetFloat(MDATA_KNIFEPLANE_OFFSET,125.0);
        bc.SetInt32(MDATA_KNIFEPLANE_CONUT,1);
        bc.SetFloat(MDATA_KNIFEPLANE_DIST,25.0);
        bc.SetBool(MDATA_KNIFEPLANE_SELECTED,false);
        bc.SetBool(MDATA_KNIFEPLANE_SELECT_CUT,false);
        bc.SetBool(MDATA_KNIFEPLANE_CUTPOLYS,true);
        return true;
    }
    if(label=="path"){
        id=ID_MODELING_KNIFE_PATH;
        data.mode=MODELINGCOMMANDMODE::EDGESELECTION;
        if(!seed(data,{16,18}))return false;
        bc.SetInt32(MDATA_KNIFEPATH_MODE,MDATA_KNIFEPATH_MODE_LOOP);
        bc.SetInt32(MDATA_KNIFEPATH_OFFSET_MODE,MDATA_KNIFEPATH_OFFSET_MODE_PROPORTIONAL);
        bc.SetFloat(MDATA_KNIFEPATH_OFFSET,0.5);
        bc.SetFloat(MDATA_KNIFEPATH_DISTANCE,50.0);
        bc.SetInt32(MDATA_KNIFEPATH_CUT_NUMBER,1);
        bc.SetBool(MDATA_KNIFEPATH_SELECTED,true);
        bc.SetBool(MDATA_KNIFEPATH_SELECT_CUT,false);
        bc.SetBool(MDATA_KNIFEPATH_CUTPOLYS,true);
        bc.SetBool(MDATA_KNIFEPATH_PRESERVE_CURVATURE,false);
        return true;
    }
    if(label=="untriangulate"){
        id=MCOMMAND_UNTRIANGULATE;
        bc.SetBool(MDATA_UNTRIANGULATE_ANGLE,true);
        bc.SetBool(MDATA_UNTRIANGULATE_NGONS,true);
        bc.SetFloat(MDATA_UNTRIANGULATE_ANGLE_RAD,0.001);
        return true;
    }
    if(label=="melt"){
        id=MCOMMAND_MELT;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        if(!seed(data,{0,1,2}))return false;
        return true;
    }
    if(label=="remove_group"){
        id=ID_NGON_REMOVE_MENU;
        return true;
    }
    if(label=="mirror"){
        id=MCOMMAND_MIRROR;
        bc.SetVector(MDATA_MIRROR_POINT,Vector(-50.0,0.0,0.0));
        bc.SetVector(MDATA_MIRROR_VECTOR,Vector(1.0,0.0,0.0));
        bc.SetBool(MDATA_MIRROR_DUPLICATE,true);
        bc.SetBool(MDATA_MIRROR_SNAPPOINTS,false);
        bc.SetBool(MDATA_MIRROR_WELD,false);
        bc.SetBool(MDATA_MIRROR_SELECTIONS,false);
        bc.SetBool(MDATA_MIRROR_ONPLANE,false);
        bc.SetFloat(MDATA_MIRROR_TOLERANCE,0);
        return true;
    }
    if(label=="automatic"){
        id=MCOMMAND_AUTOMATICUV;
        bc.SetInt32(MDATA_AUTOMATICUV_TAGINDEX,0);
        bc.SetBool(MDATA_AUTOMATICUV_OVERLAPIDENTICAL,false);
        bc.SetBool(MDATA_AUTOMATICUV_OVERLAPMIRRORED,false);
        bc.SetFloat(MDATA_AUTOMATICUV_SPACING,0.02);
        bc.SetBool(MDATA_AUTOMATICUV_USENORMALS,false);
        bc.SetFloat(MDATA_AUTOMATICUV_SPACINGASPECT,1.0);
        bc.SetBool(MDATA_AUTOMATICUV_FORCESEAMS,false);
        bc.SetFloat(MDATA_AUTOMATICUV_ALLOWSTRETCH,0.1);
        bc.SetBool(MDATA_AUTOMATICUV_MERGEMULTIOBJECT,false);
        return true;
    }
    if(label=="pack"){
        id=MCOMMAND_PACKUVRASTERIZED;
        bc.SetInt32(MDATA_AUTOMATICUV_TAGINDEX,0);
        bc.SetBool(MDATA_AUTOMATICUV_OVERLAPIDENTICAL,false);
        bc.SetBool(MDATA_AUTOMATICUV_OVERLAPMIRRORED,false);
        bc.SetFloat(MDATA_AUTOMATICUV_SPACING,0.07);
        bc.SetBool(MDATA_AUTOMATICUV_USENORMALS,false);
        bc.SetFloat(MDATA_AUTOMATICUV_SPACINGASPECT,1.0);
        bc.SetBool(MDATA_AUTOMATICUV_FORCESEAMS,false);
        bc.SetFloat(MDATA_AUTOMATICUV_ALLOWSTRETCH,0.1);
        bc.SetBool(MDATA_AUTOMATICUV_MERGEMULTIOBJECT,false);
        return true;
    }
    if(label=="unwrap"){
        id=MCOMMAND_UVUNWRAP;
        bc.SetBool(MDATA_UVUNWRAP_POLYGON,false);
        bc.SetBool(MDATA_UVUNWRAP_PIN,false);
        bc.SetBool(MDATA_UVUNWRAP_REALIGN,true);
        return true;
    }
    if(label=="relax"){
        id=MCOMMAND_UVWELDRELAX;
        bc.SetBool(MDATA_UVWELDRELAX_POLYGON,false);
        bc.SetBool(MDATA_UVWELDRELAX_PIN,false);
        bc.SetBool(MDATA_UVWELDRELAX_REALIGN,true);
        return true;
    }
    if(label=="seam"){
        id=MCOMMAND_DISCONNECT;
        data.mode=MODELINGCOMMANDMODE::POLYGONSELECTION;
        if(!seed(data,{4}))return false;
        bc.SetBool(MDATA_DISCONNECT_PRESERVEGROUPS,true);
        return true;
    }
    if(label=="cube"){
        id=MCOMMAND_MAKEEDITABLE;
        return true;
    }
    if(label=="bend0" || label=="bend1" || label=="boolean" || label=="symmetry" || label=="remesh"){
        id=MCOMMAND_CURRENTSTATETOOBJECT;
        bc.SetBool(MDATA_CURRENTSTATETOOBJECT_INHERITANCE,false);
        bc.SetBool(MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION,false);
        bc.SetBool(MDATA_CURRENTSTATETOOBJECT_NOGENERATE,false);
        bc.SetFloat(MDATA_CURRENTSTATETOOBJECT_LOD,1);
        return true;
    }
    return false;
}

struct Sample : Values {
    std::size_t budget=mesh_topology::observation_limit;
    unsigned nodes=0;
    bool capture(BaseObject* item,unsigned depth=0){
        if(!item||depth>32||++nodes>256)return false;
        hierarchy.push_back(depth);
        hierarchy.push_back(item->GetType());
        for(const auto& v:{item->GetRelPos(),item->GetRelRot(),item->GetRelScale(),
                           item->GetFrozenPos(),item->GetFrozenRot(),item->GetFrozenScale()})
            for(auto x:copied(v))hierarchy.push_back(x);
        if(!Observation::observe_mesh(item,geometry,budget)||
           !Observation::observe_mesh_tags(item,attributes,budget))return false;
        if(item->GetType()==Opolygon&&!mesh_topology::observe(static_cast<PolygonObject*>(item),topology,budget))return false;
        for(auto size:{geometry.size(),topology.size(),attributes.size()})hierarchy.push_back(static_cast<double>(size));
        for(auto* child=item->GetDown();child;child=child->GetNext())
            if(!capture(child,depth+1))return false;
        return true;
    }
};

struct Comparison {
    bool enabled=false;
    std::string pending;
    Sample expected;
    long long elapsed=0;
    bool prepare(BaseDocument* doc,const Scope& scope,std::uint32_t receiver){
        auto* clone=static_cast<BaseDocument*>(doc->GetClone(COPYFLAGS::NONE,nullptr));
        if(!clone||clone==doc)return false;
        struct Guard {BaseDocument* doc;~Guard(){BaseDocument::Free(doc);}} guard{clone};
        Scope objects;
        if(!objects.collect(clone)||!objects.align(scope))return false;
        const auto* entry=objects.get(receiver);
        if(!entry||!entry->object)return false;
        ModelingCommandData data;
        BaseContainer bc;
        data.doc=clone;data.op=entry->object;data.bc=&bc;
        data.mode=MODELINGCOMMANDMODE::ALL;data.flags=MODELINGCOMMANDFLAGS::NONE;
        Int32 id=0;
        if(!configure(pending,id,data,bc))return false;
        if(id==MCOMMAND_CURRENTSTATETOOBJECT&&!clone->ExecutePasses(nullptr,true,false,true,BUILDFLAGS::NONE))return false;
        if(id==MCOMMAND_AUTOMATICUV){
            if(data.op->GetType()!=Opolygon)return false;
            auto* uv=UVWTag::Alloc(static_cast<PolygonObject*>(data.op)->GetPolygonCount());
            if(!uv)return false;
            data.op->InsertTag(uv);
        }
        const auto start=std::chrono::steady_clock::now();
        const bool ok=SendModelingCommand(id,data);
        elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();
        if(!ok)return false;
        const auto count=data.result?data.result->GetCount():0;
        const bool detached=id==MCOMMAND_JOIN||id==MCOMMAND_SPLIT||id==MCOMMAND_CURRENTSTATETOOBJECT||id==MCOMMAND_MAKEEDITABLE;
        if(!count)return !detached&&expected.capture(entry->object);
        if(count<1||count>256)return false;
        OwnedResource<BaseObject,release_object> group(BaseObject::Alloc(Onull));
        if(!group)return false;
        BaseObject* last=nullptr;
        for(Int32 i=0;i<count;++i){
            auto* root=static_cast<BaseObject*>(data.result->GetIndex(i));
            if(!root||root->GetDocument()||root->GetUp()||root->GetNext()||root->GetPred())return false;
            if(last)root->InsertAfter(last);
            else root->InsertUnder(group.get());
            last=root;
        }
        return detached&&expected.capture(count==1?last:group.get());
    }
    bool observe(const fs::path& path,BaseDocument* doc,const Scope& scope,std::uint32_t receiver,BaseObject* item){
        if(!enabled||!fs::exists(path/"compare.next"))return true;
        std::ifstream input(path/"compare.next");
        std::string label;
        if(!item||!(input>>std::setw(32)>>label))return false;
        if(label!="read"){
            if(!pending.empty())return false;
            pending=label;
            return prepare(doc,scope,receiver);
        }
        Sample live;
        if(pending.empty()||!live.capture(item))return false;
        const char* result=expected.difference(live);
        std::ofstream output(path/"compare.result");
        output<<pending<<' '<<elapsed<<' '<<result<<'\n';
        output.close();
        pending.clear();
        expected=Sample{};
        return output.good();
    }
};
}
