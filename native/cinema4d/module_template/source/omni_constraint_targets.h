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
}
