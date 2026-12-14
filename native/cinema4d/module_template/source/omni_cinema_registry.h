#pragma once
#include "omni_cinema_parameters.h"
#include "omni_plugin_registry.h"

namespace omni {
struct CinemaRegistryAccess {
    using Node=cinema::BasePlugin;
    Node* first() const { return cinema::GetFirstPlugin(); }
    Node* next(Node* p) const { return p->GetNext(); }
    Node* child(Node* p) const { return p->GetDown(); }
    PluginRecord describe(Node* p) const {
        PluginRecord row;
        row.id=p->GetID();
        row.type=static_cast<std::int32_t>(p->GetPluginType());
        row.flags=p->GetInfo();
        row.name=convert_text(p->GetName());
        row.command=p->GetPluginType()==cinema::PLUGINTYPE::COMMAND;
        return row;
    }
};
struct CommandMetadata {
    bool found=false;
    bool state_observed=false;
    bool enabled=false;
    bool checked=false;
    Value name{};
    Value help{};
};
// Explicitly opt in to context-dependent command status. Do not CallCommand,
// inspect private plugin structures, or cache pointers to registry entries.
inline CommandMetadata inspect_command(std::int32_t id,bool query_state=false) {
    CommandMetadata result;
    if(!cinema::GeIsMainThread() || id<=0) return result;
    auto* p=cinema::FindPlugin(id,cinema::PLUGINTYPE::COMMAND);
    if(!p) return result;
    result.found=true;
    result.name=convert_text(cinema::GetCommandName(id));
    result.help=convert_text(cinema::GetCommandHelp(id));
    if(query_state) {
        result.enabled=cinema::IsCommandEnabled(id);
        result.checked=cinema::IsCommandChecked(id);
        result.state_observed=true;
    }
    return result;
}
inline bool registry_smoke(std::int32_t own_id) {
    if(!cinema::GeIsMainThread()) return false;
    const auto snapshot=observe_registry<CinemaRegistryAccess>();
    if(!snapshot.count || (snapshot.status!=RegistryStatus::complete &&
                          snapshot.status!=RegistryStatus::truncated)) return false;
    // The bounded traversal may not include our command, so use exact lookup.
    const auto command=inspect_command(own_id);
    return command.found;
}
}
