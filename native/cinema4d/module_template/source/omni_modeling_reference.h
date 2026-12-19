#pragma once
#include <chrono>
#include <fstream>
#include <iomanip>
#include <locale>

// Licensed acceptance only. Fixed fixtures, no caller-supplied IDs, command
// payloads, adapter policies, mesh readers or production postconditions.
namespace omni::external::reference {
struct Document {
    BaseDocument* doc=BaseDocument::Alloc();
    ~Document(){if(doc)BaseDocument::Free(doc);}
};
inline PolygonObject* grid(BaseDocument* doc){
    if(!doc)return nullptr;
    auto* mesh=PolygonObject::Alloc(16,9);
    if(!mesh)return nullptr;
    doc->InsertObject(mesh,nullptr,nullptr);
    auto* p=mesh->GetPointW();
    auto* f=mesh->GetPolygonW();
    if(!p||!f||mesh->GetDocument()!=doc)return nullptr;
    for(Int32 i=0;i<16;++i)p[i]=Vector(100*(i%4),100*(i/4),0);
    for(Int32 i=0;i<9;++i){
        const Int32 a=i+i/3;
        f[i]=CPolygon(a,a+1,a+5,a+4);
    }
    mesh->Message(MSG_UPDATE);
    return mesh;
}
inline bool snapshot(std::ostream& stream,const char* label,PolygonObject* mesh){
    const auto* p=mesh->GetPointR();
    const auto* f=mesh->GetPolygonR();
    const auto* selected=mesh->GetPolygonS();
    const auto n=mesh->GetPointCount();
    const auto m=mesh->GetPolygonCount();
    if(!p||!f||!selected||n<3||n>1365||m<1||m>1024||mesh->GetNgonCount())return false;
    stream<<label<<' '<<n<<' '<<m;
    for(Int32 i=0;i<n;++i)stream<<' '<<p[i].x<<' '<<p[i].y<<' '<<p[i].z;
    for(Int32 i=0;i<m;++i)stream<<' '<<f[i].a<<' '<<f[i].b<<' '<<f[i].c<<' '<<f[i].d;
    for(Int32 i=0;i<m;++i)stream<<' '<<(selected->IsSelected(i)?1:0);
    stream<<'\n';
    return stream.good();
}
inline bool run(const fs::path& directory){
    std::ofstream timing(directory/"reference.ns");
    std::ofstream stream(directory/"reference.txt",std::ios::out|std::ios::trunc);
    stream.imbue(std::locale::classic());
    stream<<std::setprecision(17);
    struct Step {const char* label;Int32 id;bool component;bool seed;};
    const Step steps[]={
        {"all",MCOMMAND_SELECTALL,true,false},
        {"none",MCOMMAND_DESELECTALL,true,true},
        {"inverse",MCOMMAND_SELECTINVERSE,true,true},
        {"grow",MCOMMAND_SELECTGROW,true,true},
        {"shrink",MCOMMAND_SELECTSHRINK,true,true},
        {"connected",MCOMMAND_SELECTCONNECTED,true,true},
        {"reverse",MCOMMAND_REVERSENORMALS,true,true},
        {"delete",MCOMMAND_DELETE,true,true},
        {"extrude",ID_MODELING_EXTRUDE_TOOL,true,true},
        {"triangulate",MCOMMAND_TRIANGULATE,false,false},
        {"subdivide",MCOMMAND_SUBDIVIDE,false,false}
    };
    Document chain;
    auto* workflow=grid(chain.doc);
    if(!workflow||!snapshot(stream,"input",workflow))return false;
    for(const auto& step:steps){
        Document isolated;
        const bool chained=step.id==ID_MODELING_EXTRUDE_TOOL||step.id==MCOMMAND_TRIANGULATE||step.id==MCOMMAND_SUBDIVIDE;
        auto* doc=chained?chain.doc:isolated.doc;
        auto* mesh=chained?workflow:grid(doc);
        if(!mesh)return false;
        if(step.seed){
            auto* selection=mesh->GetWritablePolygonS();
            if(!selection||!selection->Select(4))return false;
        }
        BaseContainer options;
        if(step.id==MCOMMAND_REVERSENORMALS)options.SetBool(MDATA_REVERSENORMALS_USERNORMALS,false);
        if(step.id==ID_MODELING_EXTRUDE_TOOL){
            options.SetFloat(MDATA_EXTRUDE_OFFSET,-10.);
            options.SetFloat(MDATA_EXTRUDE_VARIANCE,0.);
            options.SetFloat(MDATA_EXTRUDE_SUBDIVISION,2.);
            options.SetBool(MDATA_EXTRUDE_CREATENGONS,false);
            options.SetBool(MDATA_EXTRUDE_PRESERVEGROUPS,true);
            options.SetBool(MDATA_EXTRUDE_CREATECAPS,false);
            options.SetFloat(MDATA_EXTRUDE_ANGLE,3.141592653589793);
            options.SetFloat(MDATA_EXTRUDE_BEVEL,0.);
            options.SetFloat(MDATA_EXTRUDE_BEVEL_VARIANCE,0.);
        }
        if(step.id==MCOMMAND_SUBDIVIDE){
            options.SetInt32(MDATA_SUBDIVIDE_SUB,1);
            options.SetInt32(MDATA_SUBDIVIDE_SIMPLESUB,1);
            options.SetBool(MDATA_SUBDIVIDE_HYPER,false);
            options.SetInt32(MDATA_SUBDIVIDE_PATTERN,MDATA_SUBDIVIDE_PATTERN_CATMULL_CLARK);
        }
        ModelingCommandData data;
        data.doc=doc;data.op=mesh;data.bc=&options;
        data.mode=step.component?MODELINGCOMMANDMODE::POLYGONSELECTION:MODELINGCOMMANDMODE::ALL;
        data.flags=MODELINGCOMMANDFLAGS::NONE;
        const auto start=std::chrono::steady_clock::now();
        const bool ok=SendModelingCommand(step.id,data);
        timing<<std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count()<<"\n";
        if(!ok||(data.result&&data.result->GetCount())||
           doc->GetFirstObject()!=mesh||!snapshot(stream,step.label,mesh))return false;
    }
    stream.close();
    timing.close();
    if(!timing.good())return false;
    return stream.good();
}
}
