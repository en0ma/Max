#pragma once
#include <string>

namespace omni::external::description_selector {
inline constexpr int limit=4096;
inline bool identifier(const std::string& name){
    if(name.empty()||name.size()>88)return false;
    for(std::size_t i=0;i<name.size();++i){
        const char c=name[i];
        if(c!='_'&&!(c>='a'&&c<='z')&&!(c>='A'&&c<='Z')&&!(i&&c>='0'&&c<='9'))return false;
    }
    return true;
}
struct Query {
    int index=-1;
    std::string ident;
    bool parse(const std::string& name){
        if(name.rfind("ident:",0)==0){
            ident=name.substr(6);
            return identifier(ident);
        }
        if(name.rfind("identifier_at:",0)!=0||name.size()<=14||name.size()>18)return false;
        index=0;
        for(std::size_t i=14;i<name.size();++i){
            if(name[i]<'0'||name[i]>'9')return false;
            index=index*10+name[i]-'0';
        }
        return index<limit;
    }
};
}
