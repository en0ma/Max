// R004: minimal native command registration build candidate.
// Viewport and reflection probes follow after the build baseline.
#include "c4d.h"
#include "omni_cinema_handles.h"
#include "omni_scene_snapshot.h"
#include "omni_cinema_parameters.h"
#include "omni_cinema_registry.h"
#include "omni_cinema_reflection.h"
#include "omni_cinema_containers.h"
#include "omni_cinema_parameter_write.h"
#include "omni_cinema_wire.h"
#include "omni_cinema_mailbox.h"
#include "omni_persistent_scene.h"
#include "omni_native_worker.h"
#include "omni_desktop_live.h"
#include <cstring>
using namespace cinema;
namespace {
struct CinemaSceneAccess {
    using Document=BaseDocument;
    using Object=BaseObject;
    Object* first(Document* doc) { return doc->GetFirstObject(); }
    Object* next(Object* obj) { return obj->GetNext(); }
    Object* child(Object* obj) { return obj->GetDown(); }
    std::int32_t type(Object* obj) { return static_cast<std::int32_t>(obj->GetType()); }
};
class ProbeCommand final : public CommandData
{
    std::unique_ptr<omni::desktop::LiveDialog> desktop;
public:
    Bool RestoreLayout(void* secret) override {
        if(!desktop)desktop=std::make_unique<omni::desktop::LiveDialog>();
        return desktop->RestoreLayout(@PLUGIN_ID@,0,secret);
    }
    Bool Execute(BaseDocument* doc, GeDialog* parentManager) override
    {
        if (!doc || !GeIsMainThread()) return false;
        if (doc->GetFirstObject() && (doc->GetFirstObject()->GetName().StartsWith(maxon::String("OmniBridge Session Challenge ")) ||
                                      doc->GetFirstObject()->GetName().StartsWith(maxon::String("OmniBridge Resume Challenge "))))
            return omni::persistent_scene_command(doc);
        if (doc->GetFirstObject() && doc->GetFirstObject()->GetName().StartsWith(maxon::String("OmniBridge City Challenge ")))
            return omni::city_command(doc);
        // The RPC lab carrier is separate from the original one-shot smoke.
        if (doc->GetFirstObject() && doc->GetFirstObject()->GetName().StartsWith(maxon::String("OmniBridge RPC Challenge ")))
            return omni::rpc_scratch_command(doc);
        if (GeGetVersionType()!=VERSIONTYPE::COMMANDLINE &&
            (!doc->GetFirstObject() || !doc->GetFirstObject()->GetName().StartsWith(maxon::String("OmniBridge Native Challenge ")))) {
            if(!desktop)desktop=std::make_unique<omni::desktop::LiveDialog>();
            return desktop->Open(DLG_TYPE::ASYNC,@PLUGIN_ID@,-1,-1,600,180);
        }
        if (!omni::enqueue_mailbox_smoke(@MESSAGE_ID@)) return false;
        GePrint(maxon::String("OmniBridge: main-thread mailbox probe queued"));
        if (!omni::reflection_smoke()) {
            GePrint(maxon::String("OmniBridge: runtime reflection probe failed"));
            return false;
        }
        GePrint(maxon::String("OmniBridge: runtime reflection probe passed"));
        if (!omni::registry_smoke(@PLUGIN_ID@)) {
            GePrint(maxon::String("OmniBridge: installed registry probe failed"));
            return false;
        }
        GePrint(maxon::String("OmniBridge: installed registry probe passed"));
        if (!omni::scratch_container_smoke()) {
            GePrint(maxon::String("OmniBridge: isolated container probe failed"));
            return false;
        }
        if (!omni::scratch_wire_smoke()) {
            GePrint(maxon::String("OmniBridge: scratch wire protocol probe failed"));
            return false;
        }
        GePrint(maxon::String("OmniBridge: scratch wire protocol probe passed"));
        if (!omni::scratch_parameter_write_smoke()) {
            GePrint(maxon::String("OmniBridge: isolated parameter write/undo probe failed"));
            return false;
        }
        GePrint(maxon::String("OmniBridge: isolated parameter write/undo probe passed"));
        auto* object = doc->GetFirstObject();
        if (!object) {
            GePrint(maxon::String("OmniBridge: no scene object for handle smoke"));
            return false;
        }
        omni::CinemaObjectScope scope;
        omni::Handle handle;
        BaseObject* resolved = nullptr;
        if (scope.insert(doc, object, handle) != omni::Status::ok) return false;
        if (scope.resolve(doc, handle, resolved) != omni::Status::ok || resolved != object) return false;
        if (scope.release(handle) != omni::Status::ok) return false;
        if (scope.resolve(doc, handle, resolved) != omni::Status::stale || resolved) return false;
        auto snapshot = omni::observe_scene<CinemaSceneAccess, omni::CinemaObjectScope>(doc, scope);
        if (snapshot.status != omni::SnapshotStatus::complete &&
            snapshot.status != omni::SnapshotStatus::truncated) return false;
        if (!snapshot.count) return false;
        // Read only from a single explicitly selected probe object, on the main thread.
        const auto parameters = omni::observe_parameters(doc, scope, snapshot.rows[0].handle, 128, true);
        if (parameters.status != omni::ParameterStatus::complete &&
            parameters.status != omni::ParameterStatus::truncated) return false;
        GePrint(maxon::String("OmniBridge: command-scoped handle, scene and parameter probe passed"));
        GePrint(maxon::String("Parameter description records: ") + maxon::String::IntToString(static_cast<Int32>(parameters.count)));
        if (parameters.status == omni::ParameterStatus::truncated)
            GePrint(maxon::String("OmniBridge: parameter observation truncated"));
        if (snapshot.status == omni::SnapshotStatus::truncated)
            GePrint(maxon::String("OmniBridge: snapshot truncated at bounded capacity"));
        // Only the dedicated lab's freshly tagged cube is eligible for this
        // completion receipt. Never change an ordinary scene object's name.
        const maxon::String challengePrefix("OmniBridge Native Challenge ");
        const maxon::String challengeName = object->GetName();
        if (challengeName.StartsWith(challengePrefix) &&
            challengeName.GetLength() == challengePrefix.GetLength() + 32)
        {
            const maxon::String completedName = challengeName + maxon::String(" [native completed]");
            object->SetName(completedName);
            if (object->GetName() != completedName) return false;
            GePrint(maxon::String("OmniBridge: native challenge completion passed"));
            // Separate headless owner-pump evidence from the GUI CoreMessage.
            if (omni::headless_mailbox_roundtrip())
                GePrint(maxon::String("OmniBridge: headless worker owner mailbox roundtrip passed"));
            else
                GePrint(maxon::String("OmniBridge: headless worker owner mailbox roundtrip failed"));
        }
        return true;
    }
};
}
Bool cinema::PluginStart()
{
    if (!RegisterMessagePlugin(@MESSAGE_ID@, maxon::String("OmniBridge Mailbox Lab"), 0,
        NewObjClear(omni::MainMailboxMessage, @MESSAGE_ID@))) return false;
    return RegisterCommandPlugin(@PLUGIN_ID@, maxon::String("OmniBridge Live Session"), 0, nullptr,
        maxon::String("Connect the active desktop document or run headless native probes"), NewObjClear(ProbeCommand));
}
void cinema::PluginEnd() { omni::desktop::shutdown();omni::main_mailbox().close(); }
Bool cinema::PluginMessage(Int32 id, void* data)
{
    if(id==C4DPL_COMMANDLINEARGS && data) {
        auto* args=static_cast<C4DPL_CommandLineArgs*>(data);
        for(Int32 i=0;i<args->argc;++i) {
            if(!args->argv[i])continue;
            const bool inventory=std::strcmp(args->argv[i],"-omnibridge-native-inventory")==0;
            if(!inventory&&std::strcmp(args->argv[i],"-omnibridge-native-lab")!=0)continue;
            args->argv[i]=nullptr;
            if(i+1>=args->argc || !args->argv[i+1]) return false;
            const std::string workspace(args->argv[i+1]);
            args->argv[i+1]=nullptr;
            const bool ok=omni::run_native_worker(workspace,inventory);
            SetExitCode(ok?0:1);
            return ok;
        }
    }
    return id == C4DPL_INIT_SYS;
}
