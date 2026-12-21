#pragma once
#include <algorithm>
#include <vector>
#include <utility>
namespace omni::external {
// A visible description slot may have an authored target only when
// the exact current ID occurs once in the stored native alias-link set.
template<class Key,class ID>
bool patch_constraint_target(std::vector<std::pair<Key,ID>>& rows,Key key,ID prior,ID replacement){
    if(prior==replacement)return false;
    auto slot=std::find_if(rows.begin(),rows.end(),[&](const auto& row){return row.first==key;});
    if(slot==rows.end()||slot->second!=prior||
       std::count_if(rows.begin(),rows.end(),[&](const auto& row){return row.first==key;})!=1)return false;
    slot->second=replacement;return true;
}
// Initializing a visible native null link is different from guessing a
// dynamic slot. The caller has resolved its full live description first.
template<class Key,class ID>
bool initialize_constraint_target(std::vector<std::pair<Key,ID>>& rows,Key key,ID replacement){
    if(!replacement||rows.size()>=1024||std::any_of(rows.begin(),rows.end(),[&](auto row){return row.first==key;}))return false;
    rows.emplace_back(key,replacement);return true;
}
template<class Entries,class IsJoint>
bool rig_target_hierarchy(const Entries& entries,unsigned owner,unsigned target,bool tip,IsJoint joint){
    if(!target)return true;
    if(!owner||owner==target)return false;
    auto find=[&](unsigned id){return std::find_if(entries.begin(),entries.end(),[&](const auto& e){return e.id==id;});};
    const auto root=find(owner),end=find(target);
    if(root==entries.end()||end==entries.end())return false;
    if(tip&&(!joint(*root)||!joint(*end)||std::any_of(entries.begin(),entries.end(),[&](const auto& e){return e.parent==target;})))return false;
    auto current=end;
    std::vector<unsigned> seen;
    for(int depth=0;depth<64;++depth){
        if(std::find(seen.begin(),seen.end(),current->id)!=seen.end())return false;
        seen.push_back(current->id);
        const auto parent=current->parent;
        if(!parent)return !tip;
        if(tip&&(!joint(*current)||std::count_if(entries.begin(),entries.end(),[&](const auto& e){return e.parent==parent;})!=1))return false;
        if(parent==owner)return tip;
        current=find(parent);
        if(current==entries.end())return false;
    }
    return false;
}
}
