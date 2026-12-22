#pragma once
#include "omni_native_call.h"

namespace omni::external::description_selector {
// IndexBuffer projection. Each string is a byte count and UTF-8 bytes.
// A missing label (-1) is distinct from an empty string (0).
struct Page {
    static constexpr int max_rows=12, scan_limit=65536;
    int offset=0,count=0;
    bool choices=false;
    bool groups=false;
    native_call::IndexBuffer buffer;
    bool begin(const native_call::IndexBuffer& request,bool cycle){
        const auto& args=request.values;
        if(args.size()<2||args.size()>(cycle?10u:3u))return false;
        groups=!cycle&&args.size()==3;
        if(groups&&args[2]!=1)return false;
        for(auto v:args)if(v<0||v>=scan_limit)return false;
        offset=args[0];count=args[1];choices=cycle;
        if(count<1||count>(groups?8:max_rows))return false;
        buffer.values={groups?2:1,cycle?1:0,offset,-1,0};
        return true;
    }
    bool full()const{return buffer.values[4]==count;}
    void more(){buffer.values[3]=offset+buffer.values[4];}
    void text(const std::string& value,bool present=true){
        if(!present||!native_call::valid_utf8({value})){buffer.values.push_back(-1);return;}
        buffer.values.push_back(static_cast<int>(value.size()));
        for(unsigned char c:value)buffer.values.push_back(c);
    }
    bool append(const std::string& path,const std::string& ident,const std::string& label,bool present,const std::string& parent={}){
        if(choices||full()||path.empty()||path.size()>native_call::TextValue::max_size)return false;
        text(path);text(ident,!ident.empty());text(label,present);
        if(groups)text(parent,!parent.empty());
        ++buffer.values[4];
        return native_call::valid_buffer(buffer);
    }
    enum Kind { unknown, option, separator, group };
    bool choice(int id,Kind kind,const std::string& label,bool present){
        if(!choices||full())return false;
        buffer.values.push_back(id);
        buffer.values.push_back(kind);
        text(label,present);
        ++buffer.values[4];
        return native_call::valid_buffer(buffer);
    }
};
}
