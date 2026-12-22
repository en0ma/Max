#pragma once
#include "omni_desktop_transport.h"
#include "omni_generated_desktop.h"
#include "omni_desktop_edits.h"
#include "omni_external_owner.h"
#include <memory>
#include <chrono>
#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace omni::desktop {
using namespace cinema;
}
#include "omni_desktop_tag_watch.h"
#include "omni_desktop_track_watch.h"
#include "omni_desktop_geometry_watch.h"
namespace omni::desktop {
inline std::string loaded_module() {
#if defined(_WIN32)
    HMODULE module=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
        reinterpret_cast<LPCWSTR>(&loaded_module),&module))return {};
    wchar_t path[32768]{};
    const auto count=GetModuleFileNameW(module,path,32768);
    if(!count||count>=32768)return {};
    const int size=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,path,static_cast<int>(count),nullptr,0,nullptr,nullptr);
    if(size<=0)return {};
    std::string result(static_cast<std::size_t>(size),'\0');
    if(!WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,path,static_cast<int>(count),result.data(),size,nullptr,nullptr))return {};
    if(result.find_first_of("\r\n")!=std::string::npos)return {};
    return result;
#else
    return {};
#endif
}
inline std::string selected_path(const Filename& path) {
    const auto text=path.GetString();
    if(text.GetLength()>4095)return {};
    std::array<maxon::Char,16384> bytes{};
    auto converted=text.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
    if(converted==maxon::FAILED)return {};
    const auto size=converted.GetValue();
    if(size<=0||size>=static_cast<maxon::Int>(bytes.size()))return {};
    std::string result(bytes.data(),static_cast<std::size_t>(size));
    for(unsigned char c:result)if(c<32||c>126)return {};
    return result;
}
class Watch {
    struct Item {
        BaseLink* link;BaseList2D* expected;UInt32 dirty;
        BaseObject* object;BaseObject* parent;
        native_call::VectorValue position,rotation,scale;
        std::unique_ptr<TagWatch> tags;
        std::unique_ptr<TrackWatch> tracks;
        GeometryWatch geometry;
    };
    static bool geometry(BaseObject* object,std::vector<double>& out,std::size_t& budget){
        if(!object)return true;
        if(!external::Observation::observe_mesh(object,out,budget)||
           !external::Observation::observe_mesh_tags(object,out,budget))return false;
        if(object->GetType()==Opolygon)
            return external::mesh_topology::observe(static_cast<PolygonObject*>(object),out,budget);
        if(object->GetType()==Ospline){
            auto* spline=static_cast<SplineObject*>(object);
            return external::mesh_topology::selection(spline->GetPointS(),spline->GetPointCount(),out,budget)&&
                external::mesh_topology::selection(spline->GetPointH(),spline->GetPointCount(),out,budget);
        }
        return true;
    }
    BaseLink* document=nullptr;
    std::vector<Item> items;
    UInt32 dirty=0;double seconds=0;Int32 fps=0;
public:
    ~Watch(){clear();}
    void clear() {
        for(auto& item:items)BaseLink::Free(item.link);
        items.clear();BaseLink::Free(document);
    }
    bool capture(BaseDocument* doc) {
        clear();external::Scope scope;
        if(!doc||!scope.collect(doc))return false;
        document=BaseLink::Alloc();if(!document)return false;
        document->SetLink(doc);dirty=doc->GetDirty(DIRTYFLAGS::DATA);
        seconds=doc->GetTime().Get();fps=doc->GetFps();
        std::size_t tag_budget=4096,track_budget=4096,key_budget=32768,geometry_budget=external::mesh_topology::observation_limit,rig_budget=external::mesh_topology::observation_limit;
        for(const auto& entry:scope.entries) {
            auto* link=BaseLink::Alloc();if(!link){clear();return false;}
            link->SetLink(entry.node);
            auto* object=entry.object;
            items.push_back({link,entry.node,entry.node->GetDirty(DIRTYFLAGS::DATA),entry.object,
                object?object->GetUp():nullptr,
                object?external::copied(object->GetRelPos()):native_call::VectorValue{},
                object?external::copied(object->GetRelRot()):native_call::VectorValue{},
                object?external::copied(object->GetRelScale()):native_call::VectorValue{},
                object?std::make_unique<TagWatch>():nullptr,std::make_unique<TrackWatch>(),{}});
            if(!items.back().geometry.capture([&](auto& data,auto& remaining){return geometry(object,data,remaining);},geometry_budget)){clear();return false;}
            if(!items.back().tracks->capture(entry.node,track_budget,key_budget)){clear();return false;}
            if(object&&!items.back().tags->capture(object,tag_budget,[&](BaseTag* tag,auto& values){return external::ParameterOwner::desktop_rig_state(scope,tag,values,rig_budget);})){clear();return false;}
        }
        return true;
    }
    bool unchanged(BaseDocument* doc) const {
        if(!document||document->ForceGetLinkAtom()!=doc||GetActiveDocument()!=doc)return false;
        bool present=false;
        for(auto* p=GetFirstDocument();p;p=p->GetNext())if(p==doc){present=true;break;}
        if(!present||doc->GetDirty(DIRTYFLAGS::DATA)!=dirty||doc->GetTime().Get()!=seconds||doc->GetFps()!=fps)return false;
        external::Scope current;
        if(!current.collect(doc)||current.entries.size()!=items.size())return false;
        std::size_t index=0,key_budget=32768,geometry_budget=external::mesh_topology::observation_limit,rig_budget=external::mesh_topology::observation_limit;
        for(const auto& item:items) {
            // Resolve weak links before dereferencing any old pointer.
            if(item.link->GetLink(doc)!=item.expected||current.entries[index++].node!=item.expected||
               item.expected->GetDirty(DIRTYFLAGS::DATA)!=item.dirty||!item.tracks->unchanged(item.expected,doc,key_budget))return false;
            if(!item.geometry.unchanged([&](auto& data,auto& remaining){return geometry(item.object,data,remaining);},geometry_budget))return false;
            if(item.object&&(!item.tags->unchanged(item.object,doc,[&](BaseTag* tag,auto& values){return external::ParameterOwner::desktop_rig_state(current,tag,values,rig_budget);})||item.object->GetUp()!=item.parent||external::copied(item.object->GetRelPos())!=item.position||
                external::copied(item.object->GetRelRot())!=item.rotation||external::copied(item.object->GetRelScale())!=item.scale))return false;
        }
        return true;
    }
};
class LiveDialog;
inline LiveDialog* live_dialog=nullptr;
class LiveDialog final:public GeDialog {
    enum {STATUS=1001,START=1002,STOP=1003};
    Transport transport;Watch watch;
    BaseDocument* document=nullptr; // borrowed; validated by Watch before use
    std::unique_ptr<external::Owner> owner;
    std::chrono::steady_clock::time_point deadline;
    void status(const char* text){SetString(STATUS,maxon::String(text));}
    native_call::Status invoke(const typed_wire::Request& request,native_call::Result& out) {
        using native_call::Status;
        const auto* policy=find(request.identity());
        if(!policy)return Status::unknown_signature;
        if(!edit_arguments(*policy,request))return Status::invalid_arguments;
        if(!owner->desktop_permits(*policy))return Status::invalid_arguments;
        if(policy->action==Action::timeline){
            if(CheckIsRunning(CHECKISRUNNING::ANIMATIONRUNNING))return Status::invalid_arguments;
            StopAllThreads();return owner->desktop_seek(request,out);
        }
        const bool rig_property=(policy->action==Action::describe||policy->action==Action::parameter_read||policy->action==Action::parameter_change)&&external::TagOwner::is_tag(request.receiver);
        if((rig_property||policy->action==Action::rig_message)&&!owner->desktop_element(request.receiver,false,false,false,true))return Status::invalid_receiver;
        if(policy->action==Action::world) {
            auto* element=owner->desktop_element(request.receiver,true);
            if(request.count||!element)return Status::invalid_receiver;
            const auto matrix=static_cast<BaseObject*>(element)->GetMg();
            native_call::MatrixValue copied{};std::size_t i=0;
            for(const auto& v:{matrix.off,matrix.sqmat.v1,matrix.sqmat.v2,matrix.sqmat.v3})
                for(double value:{v.x,v.y,v.z})copied[i++]=value;
            out=copied;return Status::ok;
        }
        const bool weight=policy->action==Action::weight_change||policy->action==Action::weight_maps;
        if(policy->action==Action::weight_maps&&owner->desktop_staging_only(request))
            return owner->invoke(request,out);
        const bool change=changes_document(*policy,request);
        const bool insert=policy->action==Action::insert;
        if(!change&&!insert){if(policy->action==Action::save||policy->action==Action::modeling)StopAllThreads();return owner->invoke(request,out);}
        StopAllThreads();
        auto* target=change?owner->desktop_element(request.receiver,policy->action==Action::modeling||policy->action==Action::geometry_change,policy->action==Action::texture_change,policy->action==Action::track_change,rig_property||policy->action==Action::rig_message,weight):nullptr;
        if(change&&!target)return Status::invalid_receiver;
        struct Undo {
            BaseDocument* doc;external::Owner* owner;BaseList2D* target;bool track;
            bool begin(){return doc->StartUndo();}
            bool before(){return doc->AddUndo(UNDOTYPE::CHANGE,target);}
            bool after(const native_call::Result& value){
                const auto* resource=std::get_if<native_call::ResourceValue>(&value);
                target=resource?owner->desktop_element(resource->id,false,true,true,true,external::TagOwner::is_tag(resource->id)):nullptr;
                track=resource&&resource->id>0x34000000u&&resource->id<0x38000000u;
                // One root Undo retains the already attached subtree. Creating
                // extra NEWOBJ entries for its existing children would duplicate
                // ownership; StructureOwner verified the whole hierarchy first.
                return target&&doc->AddUndo(UNDOTYPE::NEWOBJ,target);
            }
            bool end(){return doc->EndUndo();}
            void publish(){
                // Notify only after the owner's independent membership/value
                // proof and Undo publication. Message is a notification.
                if(target){
                    if(track||target->GetType()==Ttexture||target->GetType()==Tphong||target->GetType()==Tcaconstraint||target->GetType()==Tcaik||target->GetType()==Tweights)target->SetDirty(DIRTYFLAGS::DATA);
                    else target->Message(MSG_UPDATE);
                }
                // Keep queued UI refresh from evaluating expressions after
                // the verified authoring boundary. Preview executes them
                // explicitly before recapturing the desktop baseline.
                doc->SetChanged();EventAdd(EVENT::NOEXPRESSION);
            }
        } undo{document,owner.get(),target,policy->action==Action::track_change};
        return undo_edit(undo,change,[&]{return owner->invoke(request,out);},out);
    }

public:
    LiveDialog(){live_dialog=this;}
    ~LiveDialog(){stop();if(live_dialog==this)live_dialog=nullptr;}
    void stop() {
        try{transport.close();}catch(...){}
        owner.reset();watch.clear();document=nullptr;
    }
    Bool CreateLayout() override {
        SetTitle(maxon::String("OmniBridge Live Session"));
        AddStaticText(STATUS,BFH_SCALEFIT,560,0,maxon::String("Select a prepared session to bind the active document."),BORDER_NONE);
        AddButton(START,BFH_LEFT,0,0,maxon::String("Start: select desktop.session"));
        AddButton(STOP,BFH_LEFT,0,0,maxon::String("Stop session"));
        SetTimer(50);return true;
    }
    Bool Command(Int32 id,const BaseContainer&) override {
        if(!GeIsMainThread())return false;
        if(id==STOP){stop();status("Stopped. Document remains open; edits remain undoable.");return true;}
        if(id!=START)return true;
        if(transport.running()){status("Stop the current session before starting another.");return true;}
        Filename selected;
        if(!selected.FileSelect(FILESELECTTYPE::ANYTHING,FILESELECT::LOAD,maxon::String("Select the prepared desktop.session file")))return true;
        try {
            const auto path=selected_path(selected),binary=loaded_module();
            document=GetActiveDocument();
            if(path.empty()||binary.empty()||!document||!watch.capture(document)){stop();status("Could not bind this Windows document or session path.");return true;}
            owner=std::make_unique<external::Owner>(document,fs::path(path).parent_path(),true);
            if(!owner->valid()){stop();status("Document exceeds the reviewed desktop scope.");return true;}
            if(!transport.start(fs::path(path),std::to_string(GetC4DVersion())+"\n"+binary)){
                stop();status("Invalid or already used session. Prepare a fresh session.");return true;
            }
            deadline=std::chrono::steady_clock::now()+std::chrono::minutes(15);
            status("Bound to the current document. Waiting for the Python MCP bridge.");
        }catch(...){stop();status("Could not start desktop session.");}
        return true;
    }
    void Timer(const BaseContainer&) override {
        if(!GeIsMainThread()||!transport.running())return;
        try {
            if(std::chrono::steady_clock::now()>=deadline||!watch.unchanged(document)){
                stop();status("Session ended: document changed, closed, switched, or timed out. Prepare a fresh session.");return;
            }
            std::string raw;const auto state=transport.poll(raw);
            if(state==Poll::idle)return;
            if(state!=Poll::request){stop();status("Desktop session stopped.");return;}
            typed_wire::Response response;
            const std::vector<std::uint8_t> bytes(raw.begin(),raw.end());
            if(!typed_wire::owner_exchange(bytes,[&](const typed_wire::Request& r,native_call::Result& out){return invoke(r,out);},response)){
                stop();status("Invalid native request; session ended.");return;
            }
            const bool uncertain=response.bytes[28]==1||response.bytes[28]==4;
            if(!transport.complete(std::string(reinterpret_cast<const char*>(response.bytes.data()),response.size))){
                stop();status("Could not publish native receipt; session ended.");return;
            }
            if(uncertain||!watch.capture(document)){stop();status("Native execution uncertain; session ended. Undo is available.");return;}
            deadline=std::chrono::steady_clock::now()+std::chrono::minutes(15);
            status("Connected. Native request completed in the visible document.");
        }catch(...){stop();status("Desktop session ended after a native transport error.");}
    }
    Bool AskClose() override {stop();return false;}
    void DestroyWindow() override {stop();}
};
inline void shutdown(){if(live_dialog)live_dialog->stop();}
}
