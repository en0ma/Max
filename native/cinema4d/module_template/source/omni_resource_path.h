#pragma once
#include <vector>
#include <algorithm>
#include <cstddef>
namespace omni::native_call {
// A borrowed identity binds the full owner-relative membership path AND
// the observed ancestor chain. Re-resolve from the live root before touching
// any cached pointer. Pointer values are comparison tokens only.
template<class T> struct MembershipPath {
    std::vector<std::size_t> indexes;
    std::vector<T*> ancestors;
    enum class Search { found,missing,invalid };
    template<class Next,class Child>
    static Search scan(T* first,T* target,Next next,Child child,MembershipPath& path,
                     std::vector<T*>& seen,unsigned depth=0) {
        if(depth>=32)return Search::invalid;
        std::size_t index=0;
        for(auto* node=first;node;node=next(node),++index) {
            if(seen.size()>=1024||std::find(seen.begin(),seen.end(),node)!=seen.end())return Search::invalid;
            seen.push_back(node);path.indexes.push_back(index);path.ancestors.push_back(node);
            if(node==target)return Search::found;
            if(auto* below=child(node);below){
                const auto result=scan(below,target,next,child,path,seen,depth+1);
                if(result!=Search::missing)return result;
            }
            path.indexes.pop_back();path.ancestors.pop_back();
        }
        return Search::missing;
    }
    template<class Next,class Child>
    static bool locate(T* first,T* target,Next next,Child child,MembershipPath& out) {
        out={};std::vector<T*> seen;
        if(target&&scan(first,target,next,child,out,seen)==Search::found&&!out.indexes.empty())return true;
        out={};return false;
    }
    template<class Next,class Child>
    T* resolve(T* first,Next next,Child child)const {
        if(indexes.empty()||indexes.size()!=ancestors.size()||indexes.size()>32)return nullptr;
        auto* node=first;
        for(std::size_t i=0;i<indexes.size();++i) {
            if(indexes[i]>=1024)return nullptr;
            for(std::size_t j=0;j<indexes[i]&&node;++j)node=next(node);
            if(!node||node!=ancestors[i])return nullptr;
            if(i+1<indexes.size())node=child(node);
        }
        return node;
    }
};
}
