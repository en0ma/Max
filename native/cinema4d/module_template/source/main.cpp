// R004: minimal native command registration build candidate.
// Viewport and reflection probes follow after the build baseline.
#include "c4d.h"
using namespace cinema;
namespace {
class ProbeCommand final : public CommandData
{
public:
    Bool Execute(BaseDocument* doc, GeDialog* parentManager) override
    {
        GePrint(maxon::String("OmniBridge native command executed"));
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
