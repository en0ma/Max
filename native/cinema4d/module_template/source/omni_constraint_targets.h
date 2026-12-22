#pragma once
#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>
#include <utility>
namespace omni::external {
// A negative sentinel is outside the legacy [0,1] weight domain.
// Consume only the exact live shape, never caller-provided iteration bounds.
struct RigPrior {
    const std::vector<double>& data;
    std::size_t cursor=0;
    bool extended=false,has_fields=false;
    explicit RigPrior(const std::vector<double>& values):data(values){
        extended=!data.empty()&&data.front()==-1.;
        if(extended)++cursor;
    }
    bool take(double value){return cursor<data.size()&&data[cursor++]==value;}
    bool row(std::size_t flags,std::size_t fields){
        if(flags>16||fields>8)return false;
        has_fields|=fields!=0;
        return extended?(take(double(flags))&&take(double(fields))):fields==0;
    }
    bool path(int id,int type,int creator){return extended&&take(id)&&take(type)&&take(creator);}
    bool done()const{return cursor==data.size()&&extended==has_fields;}
};
template<class Rows,class Link,class Weight,class Control>
bool rig_groups(const Rows& rows,Link link,Weight weight,Control control,std::vector<std::vector<std::size_t>>& groups){
    groups.clear();
    for(std::size_t i=0;i<rows.size();++i)if(link(rows[i])){
        if(rows[i].group.empty()||groups.size()>=32)return false;
        std::vector<std::size_t> group;std::size_t links=0,weights=0;
        for(std::size_t j=0;j<rows.size();++j)if(rows[j].group==rows[i].group){
            if(!(link(rows[j])||weight(rows[j])||control(rows[j])))return false;
            links+=link(rows[j]);weights+=weight(rows[j]);group.push_back(j);
        }
        if(links!=1||weights!=1)return false;
        groups.push_back(std::move(group));
    }
    return !groups.empty();
}
template<class Rows,class Groups>
bool rig_group_field(const Rows& rows,const Groups& groups,const std::string& path,const std::string& parent){
    for(const auto& target:groups)if(parent==rows[target.front()].group)
        return std::any_of(target.begin(),target.end(),[&](auto i){return rows[i].path==path;});
    return true;
}
template<class Order>
bool rig_permutation(const Order& order,std::size_t count){
    if(count<2||count>16||order.size()!=count)return false;
    std::vector<bool> seen(count,false);bool changed=false;
    for(std::size_t i=0;i<count;++i){
        if(order[i]<0||static_cast<std::size_t>(order[i])>=count||seen[order[i]])return false;
        seen[order[i]]=true;changed|=static_cast<std::size_t>(order[i])!=i;
    }
    return changed;
}
// Decode deletion priors by slot, never by object identity. Null slots
// consume no resource ID. Compare encoded counts without negating wire input.
template<class Resources,class Selection>
bool rig_delete_prior(const Resources& assigned,const Selection& selection,const std::vector<std::size_t>& flags,
                      std::vector<unsigned>& ids){
    ids.clear();
    if(flags.size()<2||flags.size()>16||selection.size()!=flags.size()+1||assigned.count>assigned.ids.size())return false;
    std::size_t cursor=0;
    for(std::size_t i=0;i<flags.size();++i){
        if(flags[i]>16)return false;
        const int count=static_cast<int>(flags[i]);
        if(selection[i+1]==-1-count)ids.push_back(0);
        else {
            if(selection[i+1]!=count||cursor>=assigned.count||!assigned.ids[cursor])return false;
            ids.push_back(assigned.ids[cursor++]);
        }
    }
    return cursor==assigned.count;
}
// Keep survivor order stable and move only the selected logical row to the
// final native slot. The public Remove command then deletes that final slot.
inline bool rig_remove_order(std::size_t count,int selected,std::vector<std::int32_t>& order){
    order.clear();
    if(count<2||count>16||selected<0||static_cast<std::size_t>(selected)>=count)return false;
    for(std::size_t i=0;i<count;++i)if(i!=static_cast<std::size_t>(selected))order.push_back(static_cast<std::int32_t>(i));
    order.push_back(selected);return true;
}
template<class Rows,class Indices,class Same>
bool rig_removed_projection(const Rows& before,const Rows& after,const Indices& removed,Same same){
    if(removed.empty()||before.size()!=after.size()+removed.size())return false;
    std::size_t cursor=0;
    for(std::size_t i=0;i<before.size();++i){
        if(std::find(removed.begin(),removed.end(),i)!=removed.end())continue;
        if(cursor>=after.size()||!same(before[i],after[cursor++]))return false;
    }
    return cursor==after.size();
}
template<class Rows,class IsLink,class Same,class NewValue>
bool appended_rig_target(const Rows& before,const Rows& after,IsLink link,Same same,NewValue valid_new){
    if(before.empty()||before.size()>512||after.size()<=before.size()||after.size()>512||after.size()-before.size()>16)return false;
    for(const auto* rows:{&before,&after})for(std::size_t i=0;i<rows->size();++i)
        for(std::size_t j=0;j<i;++j)if((*rows)[i].path==(*rows)[j].path)return false;
    std::size_t old_links=0,new_links=0,matched=0;
    for(const auto& row:before)old_links+=link(row);
    if(old_links<1||old_links>=32)return false;
    for(const auto& row:after){
        auto old=std::find_if(before.begin(),before.end(),[&](const auto& r){return r.path==row.path;});
        if(old!=before.end()){
            if(static_cast<std::size_t>(old-before.begin())!=matched++||!same(*old,row))return false;
        }else{
            if(!valid_new(row))return false;
            new_links+=link(row);
        }
    }
    return matched==before.size()&&new_links==1;
}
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
// Aliases belong to description slots. Equal object IDs do not imply
// equal rows, and a never-initialized null may have no stored alias.
template<class Key,class ID>
bool rig_slot_alias(std::vector<std::pair<Key,ID>>& rows,Key key,ID prior,ID next,bool remove=false){
    const auto slot=std::find_if(rows.begin(),rows.end(),[&](auto row){return row.first==key;});
    if(slot==rows.end())return !prior&&(remove||!next||initialize_constraint_target(rows,key,next));
    if(slot->second!=prior||std::count_if(rows.begin(),rows.end(),[&](auto row){return row.first==key;})!=1)return false;
    if(remove)rows.erase(slot);
    else slot->second=next;
    return true;
}
template<class Entries,class IsJoint>
bool rig_side_tree(const Entries& entries,unsigned root,IsJoint joint){
    std::vector<std::pair<unsigned,int>> pending{{root,1}};std::vector<unsigned> seen;
    while(!pending.empty()){
        const auto [id,depth]=pending.back();pending.pop_back();
        if(depth>4||seen.size()>=64||std::find(seen.begin(),seen.end(),id)!=seen.end())return false;
        seen.push_back(id);
        const auto row=std::find_if(entries.begin(),entries.end(),[&](const auto& e){return e.id==id;});
        if(row==entries.end()||!joint(*row))return false;
        for(const auto& child:entries)if(child.parent==id){if(pending.size()>=64)return false;pending.emplace_back(child.id,depth+1);}
    }
    return true;
}
template<class Entries,class IsJoint>
bool rig_target_hierarchy(const Entries& entries,unsigned owner,unsigned target,bool tip,IsJoint joint,bool leaf_branches=false){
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
        if(tip){
            if(!joint(*current))return false;
            std::size_t siblings=0;
            for(const auto& entry:entries)if(entry.parent==parent){
                if(++siblings>16)return false;
                if(entry.id!=current->id&&(!leaf_branches||!rig_side_tree(entries,entry.id,joint)))return false;
            }
        }
        if(parent==owner)return tip;
        current=find(parent);
        if(current==entries.end())return false;
    }
    return false;
}
}
