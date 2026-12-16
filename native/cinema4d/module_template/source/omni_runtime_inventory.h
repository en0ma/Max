#pragma once
#include "omni_cinema_registry.h"
#include "omni_cinema_reflection.h"
#include "omni_graph_build_config.h"
#if OMNI_COMMAND_REGISTRY_AVAILABLE
#include "maxon/commandbase.h"
#include "omni_public_command_declarations.h"
#endif
#include <unordered_set>
#include <vector>
#include <string>
namespace omni::runtime_inventory {
constexpr std::size_t visit_limit=16384;
constexpr std::size_t byte_limit=16*1024*1024;
inline std::string text_token(const Value& value) {
    if(value.kind!=ValueKind::text)return "-";
    if(!value.text_size)return "-";
    constexpr char hex[]="0123456789abcdef";
    std::string out;
    for(std::size_t i=0;i<value.text_size;++i){
        const auto ch=static_cast<unsigned char>(value.text[i]);
        out+=hex[ch>>4];out+=hex[ch&15];
    }
    return out;
}
// Public registry enumeration only. No command execution, state queries,
// plugin data casts, private keys, pointers or unclassified reflection IDs.
inline bool collect(const std::string& nonce,std::string& receipt){
    if(!cinema::GeIsMainThread())return false;
    receipt="OBI1 "+nonce+" "+std::to_string(cinema::GetC4DVersion())+"\n";
    std::vector<cinema::BasePlugin*> pending;
    std::unordered_set<const cinema::BasePlugin*> seen;
    std::unordered_set<std::int32_t> command_ids;
    if(auto* first=cinema::GetFirstPlugin())pending.push_back(first);
    std::size_t unnamed=0;
    std::size_t duplicate=0;
    while(!pending.empty()&&seen.size()<visit_limit){
        auto* node=pending.back();
        pending.pop_back();
        if(!seen.insert(node).second)return false;
        if(node->GetPluginType()==cinema::PLUGINTYPE::COMMAND){
            const auto id=node->GetID();
            if(id<=0||!command_ids.insert(id).second){++duplicate;}
            else{
                const auto name=convert_text(cinema::GetCommandName(id));
                const auto help=convert_text(cinema::GetCommandHelp(id));
                if(name.kind!=ValueKind::text||!name.text_size){++unnamed;}
                else receipt+="C "+std::to_string(id)+" "+text_token(name)+" "+text_token(help)+"\n";
            }
        }
        if(auto* next=node->GetNext())pending.push_back(next);
        if(auto* child=node->GetDown())pending.push_back(child);
        if(receipt.size()>byte_limit||pending.size()>visit_limit)return false;
    }
    receipt+="P "+std::to_string(seen.size())+" "+std::to_string(command_ids.size())+" "+
        std::to_string(unnamed)+" "+std::to_string(duplicate)+" "+(pending.empty()?"1":"0")+"\n";
    std::array<std::size_t,6> kinds{};
    std::size_t visited=0;
    bool truncated=false;
    auto reflected=maxon::reflection::Member::GetMembers([&](const maxon::reflection::Member& member)->maxon::Result<maxon::Bool>{
        if(visited>=visit_limit){truncated=true;return false;}
        ++visited;
        ++kinds[static_cast<std::size_t>(reflection_kind(member.GetKind()))];
        return true;
    });
    if(reflected==maxon::FAILED)return false;
    receipt+="R "+std::to_string(visited)+" "+(!truncated&&reflected.GetValue()?"1":"0");
    for(auto count:kinds)receipt+=" "+std::to_string(count);
    receipt+="\n";
    // Reuse the existing exact public IsPure ABI probe. A nonmatching
    // installation is recorded as unavailable, not an invented success.
    const auto proof=verify_reflected_purity_member();
    receipt+="I "+std::to_string(static_cast<int>(proof))+"\n";
#if OMNI_COMMAND_REGISTRY_AVAILABLE
    std::size_t modern=0;
    std::size_t matched=0;
    bool modern_complete=true;
    for(const auto& entry:maxon::CommandClasses::GetEntriesWithId()){
        if(modern>=visit_limit){modern_complete=false;break;}
        ++modern;
        const auto id=convert_text(entry.GetKey().ToString());
        if(id.kind!=ValueKind::text)continue;
        const std::string_view key(id.text.data(),id.text_size);
        for(const auto& declaration:public_commands::declarations){
            if(declaration.id!=key)continue;
            receipt+="D "+text_token(text_value(declaration.name.data(),declaration.name.size()))+" "+text_token(id)+"\n";
            ++matched;
            break;
        }
        if(receipt.size()>byte_limit)return false;
    }
    receipt+="M "+std::to_string(modern)+" "+(modern_complete?"1":"0")+" "+std::to_string(matched)+"\n";
#else
    receipt+="M -1 0 0\n";
#endif
    receipt+="END\n";
    return receipt.size()<=byte_limit;
}
}
