// R004: minimal native command registration build candidate.
// Viewport and reflection probes follow after the build baseline.
#include "c4d.h"
#include "omni_cinema_handles.h"
using namespace cinema;
namespace {
class ProbeCommand final : public CommandData
{
public:
    Bool Execute(BaseDocument* doc, GeDialog* parentManager) override
    {
        if (!doc || !GeIsMainThread()) return false;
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
        GePrint(maxon::String("OmniBridge: command-scoped native handle smoke passed"));
        return true;
    }
};
}
Bool cinema::PluginStart()
{
    return RegisterCommandPlugin(@PLUGIN_ID@, maxon::String("OmniBridge Native Probe"), 0, nullptr,
        maxon::String("Native command smoke test"), NewObjClear(ProbeCommand));
}
void cinema::PluginEnd() {}
Bool cinema::PluginMessage(Int32 id, void* data)
{
    return id == C4DPL_INIT_SYS;
}
