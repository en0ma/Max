#pragma once
// Main-thread, nonblocking typed mailbox. Only a locally prepared, explicitly
// selected session grant can bind a desktop document. No network listener.
#include <filesystem>
#include <fstream>
#include <string>
#include <thread>
#include <cstdint>

namespace omni::desktop {
namespace fs=std::filesystem;
inline bool hex(const std::string& value,std::size_t size) {
    if(value.size()!=size)return false;
    for(char c:value)if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;
    return true;
}
inline bool read_file(const fs::path& path,std::string& data,std::size_t limit) {
    if(fs::is_symlink(path)||!fs::is_regular_file(path)||fs::file_size(path)>limit)return false;
    data.resize(static_cast<std::size_t>(fs::file_size(path)));
    std::ifstream stream(path,std::ios::binary);
    if(!stream||(!data.empty()&&!stream.read(data.data(),static_cast<std::streamsize>(data.size()))))return false;
    return stream.peek()==std::char_traits<char>::eof();
}
inline bool publish_file(const fs::path& path,const std::string& data) {
    auto temp=path;temp+=".tmp";
    if(fs::exists(path)||fs::is_symlink(path)||fs::exists(temp)||fs::is_symlink(temp))return false;
    {std::ofstream out(temp,std::ios::binary);
     if(!out||!out.write(data.data(),static_cast<std::streamsize>(data.size())))return false;
     out.close();if(!out)return false;}
    fs::rename(temp,path);return true;
}
inline std::uint32_t sequence(const std::string& raw) {
    if(raw.size()<8)return 0;
    std::uint32_t value=0;
    for(unsigned i=0;i<4;++i)value|=static_cast<std::uint32_t>(static_cast<unsigned char>(raw[i+4]))<<(8*i);
    return value;
}
enum class Poll { idle, request, closed, failed };
class Transport {
    fs::path directory;
    std::string grant,nonce,correlation;
    std::thread::id owner=std::this_thread::get_id();
    std::uint32_t next=1;
    bool active=false,claimed=false,pending=false;
public:
    bool running()const{return active;}
    bool start(const fs::path& selected,const std::string& identity) {
        if(std::this_thread::get_id()!=owner||active||!selected.is_absolute()||selected.filename()!="desktop.session"||
           fs::is_symlink(selected.parent_path())||!fs::is_directory(selected.parent_path()))return false;
        std::string token;
        if(!read_file(selected,token,102)||token.size()!=102||token.compare(0,5,"OBD1 ")||token[37]!=' '||
           !hex(token.substr(5,32),32)||!hex(token.substr(38),64))return false;
        if(selected.parent_path().filename()!="omni-"+token.substr(5,32))return false;
        if(std::distance(fs::directory_iterator(selected.parent_path()),fs::directory_iterator{})!=1)return false;
        directory=selected.parent_path();grant=token;nonce=token.substr(5,32);
        next=1;claimed=false;pending=false;
        if(!publish_file(directory/"desktop.ready","OBD1 "+nonce+" "+identity))return false;
        active=true;return true;
    }
    Poll poll(std::string& raw) {
        if(std::this_thread::get_id()!=owner||!active||pending)return Poll::failed;
        if(fs::exists(directory/"desktop.stop")||fs::is_symlink(directory/"desktop.stop")) {
            std::string value;
            if(!read_file(directory/"desktop.stop",value,102)||value!=grant)return Poll::failed;
            return Poll::closed;
        }
        if(!claimed) {
            const auto claim=directory/"desktop.claim";
            if(!fs::exists(claim)&&!fs::is_symlink(claim))return Poll::idle;
            std::string value;
            if(!read_file(claim,value,102)||value!=grant||!publish_file(directory/"desktop.accepted","OBD1 "+nonce))return Poll::failed;
            claimed=true;
        }
        const auto request=directory/(std::to_string(next)+".request");
        if(!fs::exists(request)&&!fs::is_symlink(request))return Poll::idle;
        if(next>=1024||!read_file(request,raw,65536)||raw.size()<32||raw.compare(0,4,"OB03")||sequence(raw)!=next)return Poll::failed;
        correlation=raw.substr(4,24);pending=true;return Poll::request;
    }
    bool complete(const std::string& response) {
        if(std::this_thread::get_id()!=owner||!active||!pending||response.size()<32||response.size()>32804||
           response.compare(0,4,"OR03")||response.substr(4,24)!=correlation)return false;
        if(!publish_file(directory/(std::to_string(next)+".response"),response))return false;
        ++next;pending=false;return true;
    }
    void close() {
        if(std::this_thread::get_id()!=owner||!active)return;
        active=false;pending=false;
        if(!fs::exists(directory/"desktop.closed"))publish_file(directory/"desktop.closed","OBD1 "+nonce);
        grant.clear();correlation.clear();
    }
};
}
