#pragma once
// Explicit, dedicated Commandline.exe lab only. No network listener,
// credentials, arbitrary file selectors or Python SDK bootstrap.
// Workspace is provisioned by a trusted local launcher with exclusive access.
#include "omni_persistent_scene.h"
#include "omni_native_artifacts.h"
#include "omni_external_owner.h"
#include "omni_runtime_inventory.h"
#include <filesystem>
#include <fstream>
#include <chrono>
#include <thread>
#include <string>
#include <vector>

namespace omni {
namespace native_worker {
namespace fs=std::filesystem;
constexpr std::size_t max_frame=typed_wire::max_request;
inline bool publish(const fs::path& path,const std::string& data) {
    auto temporary=path;temporary+=".tmp";
    if(fs::exists(path)||fs::is_symlink(path)||fs::exists(temporary)||fs::is_symlink(temporary))return false;
    {std::ofstream stream(temporary,std::ios::binary|std::ios::out);
     if(!stream)return false;
     stream.write(data.data(),static_cast<std::streamsize>(data.size()));
     stream.close();if(!stream)return false;}
    fs::rename(temporary,path);
    return true;
}
inline bool read(const fs::path& path,std::string& data,std::size_t limit) {
    if(fs::is_symlink(path)||!fs::is_regular_file(path)||fs::file_size(path)>limit)return false;
    const auto size=fs::file_size(path);
    data.resize(static_cast<std::size_t>(size));
    std::ifstream stream(path,std::ios::binary);
    if(!stream)return false;
    if(size && !stream.read(data.data(),static_cast<std::streamsize>(size)))return false;
    return stream.peek()==std::char_traits<char>::eof();
}
inline std::uint32_t word(const std::string& s,std::size_t n) {
    if(n+4>s.size())return 0;
    std::uint32_t out=0;
    for(std::size_t i=0;i<4;++i)out|=static_cast<std::uint32_t>(static_cast<unsigned char>(s[n+i]))<<(8*i);
    return out;
}
inline bool supported(const std::string& raw,std::uint32_t sequence) {
    if(raw.size()<8 || raw.size()>typed_wire::max_request || word(raw,4)!=sequence)return false;
    // Only the existing compiled managed catalog. Artifact routes are
    // independently completed by the native owner before a receipt.
    if(raw.compare(0,4,"OB01")==0) {
        if(raw.size()!=wire::Request{}.size())return false;
        const auto op=word(raw,8);
        return op>=4 && op<=53;
    }
    if(raw.compare(0,4,"OB02")==0) {
        if(raw.size()!=signature_wire::Request{}.size())return false;
        signature_wire::Request request{};
        for(std::size_t i=0;i<request.size();++i)request[i]=static_cast<std::uint8_t>(raw[i]);
        wire::Request decoded{};
        const signature_wire::Route* route=nullptr;
        return signature_wire::decode(request,signature_wire::managed_routes,decoded,&route) &&
            route && word(raw,4)==sequence &&
            (signature_wire::read_policy(signature_wire::direct_reads,route->id) ||
             signature_wire::write_policy(signature_wire::direct_writes,route->id));
    }
    if(raw.compare(0,4,"OB03")==0) {
        std::vector<std::uint8_t> bytes(raw.begin(),raw.end());
        typed_wire::Request request{};
        if(!typed_wire::decode(std::span<const std::uint8_t>(bytes),request))return false;
        const auto id=request.identity().substr(3);
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        // The native owner verifies reviewed signatures and the worker
        // journals independently read-back mutations before issuing receipts.
        if(discovery_owner::find(ob_discovered::policies,request.identity()) ||
           discovery_owner::find_mutation(ob_discovered::mutations,request.identity()))return true;
#endif
        return contextual::find(request.identity()) || signature_wire::read_policy(signature_wire::direct_reads,id) ||
               signature_wire::write_policy(signature_wire::direct_writes,id);
    }
    return false;
}
inline bool exchange(BaseDocument* doc,const std::string& nonce,const std::string& raw,std::string& result,bool resume=false,contextual::Owner* context=nullptr) {
    constexpr char hex[]="0123456789abcdef";
    std::string challenge=(resume?"OmniBridge Resume Challenge ":"OmniBridge Session Challenge ")+nonce+" ";
    for(unsigned char b:raw){challenge+=hex[b>>4];challenge+=hex[b&15];}
    std::string receipt;
    if(!persistent_scene_exchange(doc,challenge,receipt,context))return false;
    const std::string prefix="OmniBridge Session Response "+nonce+" ";
    if(receipt.compare(0,prefix.size(),prefix)!=0 || (receipt.size()-prefix.size())%2 ||
       receipt.size()>prefix.size()+2*max_frame)return false;
    result.clear();
    for(std::size_t i=prefix.size();i<receipt.size();i+=2) {
        const int hi=rpc_hex(receipt[i]),lo=rpc_hex(receipt[i+1]);
        if(hi<0||lo<0)return false;
        result+=static_cast<char>(16*hi+lo);
    }
    return !result.empty();
}
}
inline bool run_native_worker(const std::string& workspace,bool inventory=false) {
    using namespace native_worker;
    // This intentionally owns the main thread for a dedicated command-line
    // process. It must never block an ordinary Cinema 4D GUI session.
    if(!GeIsMainThread() || GeGetVersionType()!=VERSIONTYPE::COMMANDLINE)return false;
    try {
        const fs::path directory(workspace);
        if(!directory.is_absolute()||fs::is_symlink(directory)||!fs::is_directory(directory))return false;
        const std::string name=directory.filename().string();
        if(name.size()!=37||name.compare(0,5,"omni-")!=0)return false;
        const std::string nonce=name.substr(5);
        for(char c:nonce)if(rpc_hex(c)<0)return false;
        // Resume only from the three fixed, locally staged checkpoint
        // files. Never load an agent-selected filesystem path.
        const bool external_input=fs::exists(directory/"external-input.c4d");
        const bool resume=!external_input&&!fs::is_empty(directory);
        struct Owner { BaseDocument* doc=nullptr; ~Owner(){if(doc)BaseDocument::Free(doc);} } owned;
        std::uint32_t start=0;
        native_artifacts::DiscoveryJournal journal;
        if(external_input) {
            const auto source=directory/"external-input.c4d";
            if(!fs::is_regular_file(source)||fs::is_symlink(source)||!fs::file_size(source)||fs::file_size(source)>512ull*1024*1024||
               std::distance(fs::directory_iterator(directory),fs::directory_iterator{})!=1)return false;
            owned.doc=LoadDocument(Filename(source.string().c_str()),SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
            if(!owned.doc)return false;
        } else if(resume) {
            std::size_t entries=0;
            for(const auto& entry:fs::directory_iterator(directory)) {
                const auto name=entry.path().filename().string();
                if(++entries>3||entry.is_symlink()||!entry.is_regular_file()||
                    (name!="resume.c4d"&&name!="resume.state"&&name!="resume.sequence"))return false;
            }
            if(entries!=3)return false;
            std::string raw_sequence,raw_state;
            const auto source=directory/"resume.c4d";
            if(!read(directory/"resume.sequence",raw_sequence,4)||raw_sequence.size()!=4||
               !read(directory/"resume.state",raw_state,4+8*262144)||
               !fs::file_size(source)||fs::file_size(source)>512ull*1024*1024)return false;
            start=word(raw_sequence,0);
            if(!start||start>=ob_scene::scene_limit)return false;
            owned.doc=LoadDocument(Filename(source.string().c_str()),SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
            native_artifacts::State expected,actual;
            if(!owned.doc||!native_artifacts::decode_state(raw_state,expected)||
               !native_artifacts::observe(owned.doc,start,actual)||
               !journal.restore(owned.doc,start,expected,actual))return false;
        } else {
            owned.doc=BaseDocument::Alloc();
            if(!owned.doc)return false;
            owned.doc->SetFps(24);
            auto* root=BaseObject::Alloc(Onull);
            if(!root)return false;
            owned.doc->InsertObject(root,nullptr,nullptr);
            root->SetName(maxon::String("OmniBridge Native Scene"));
        }
        if(inventory){
            std::string receipt;
            if(!runtime_inventory::collect(nonce,receipt)||!publish(directory/"runtime-inventory.private",receipt))return false;
        }
        if(external_input) {
            external::Owner external_owner(owned.doc,directory);
            std::string ready="OBN1 "+nonce+" "+std::to_string(GetC4DVersion())+" 0 G"+std::to_string(OMNI_GRAPH_AVAILABLE);
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
            ready+=" D"+std::string(ob_discovered::policy_marker);
#endif
            if(!external_owner.valid()||!publish(directory/"ready",ready))return false;
            using Clock=std::chrono::steady_clock;
            auto deadline=Clock::now()+std::chrono::minutes(5);
            for(std::uint32_t seq=1;seq<=ob_scene::scene_limit;) {
                if(Clock::now()>=deadline)return false;
                const auto stop=directory/"stop";
                if(fs::exists(stop)||fs::is_symlink(stop)) {
                    std::string token;
                    return read(stop,token,32)&&token==nonce&&publish(directory/"closed","OBN1 "+nonce);
                }
                const auto request=directory/(std::to_string(seq)+".request");
                if(!fs::exists(request)&&!fs::is_symlink(request)) {std::this_thread::sleep_for(std::chrono::milliseconds(20));continue;}
                std::string raw;
                if(!read(request,raw,max_frame)||word(raw,4)!=seq)return false;
                std::vector<std::uint8_t> bytes(raw.begin(),raw.end());
                typed_wire::Response response;
                if(!typed_wire::owner_exchange(bytes,[&](const typed_wire::Request& r,native_call::Result& v){return external_owner.invoke(r,v);},response))return false;
                // Publish a fixed, correlated phase before the failed response.
                // No exception text, paths, SDK declarations or scene data.
                if(response.bytes[28]==4&&external_owner.diagnostic()&&
                   !publish(directory/(std::to_string(seq)+".diagnostic"),
                       "OBD1 "+nonce+" "+std::to_string(seq)+" "+external_owner.diagnostic()))return false;
                if(!publish(directory/(std::to_string(seq)+".response"),std::string(reinterpret_cast<const char*>(response.bytes.data()),response.size)))return false;
                if(external_owner.complete())return publish(directory/"closed","OBN1 "+nonce);
                if(response.bytes[28]==1||response.bytes[28]==4)return false;
                ++seq;deadline=Clock::now()+std::chrono::minutes(5);
            }
            return publish(directory/"closed","OBN1 "+nonce);
        }
        // The bounded managed dispatcher operates on an explicitly owned
        // document. No active UI document is used.
        std::string ready="OBN1 "+nonce+" "+std::to_string(GetC4DVersion())+" "+std::to_string(start);
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
        ready+=" D"+std::string(ob_discovered::policy_marker);
#endif
        if(!publish(directory/"ready",ready))return false;
        using Clock=std::chrono::steady_clock;
        auto deadline=Clock::now()+std::chrono::minutes(5);
        contextual::Owner context(owned.doc);
        native_artifacts::State undo_state;
        bool undo_active=false;
        for(std::uint32_t seq=start+1;seq<=ob_scene::scene_limit;) {
            if(Clock::now()>=deadline)return false;
            const auto stop=directory/"stop";
            if(fs::exists(stop)||fs::is_symlink(stop)) {
                std::string token;
                if(!read(stop,token,32)||token!=nonce)return false;
                return publish(directory/"closed","OBN1 "+nonce);
            }
            const auto request=directory/(std::to_string(seq)+".request");
            if(!fs::exists(request)&&!fs::is_symlink(request)) {
                std::this_thread::sleep_for(std::chrono::milliseconds(20));continue;
            }
            std::string raw,result;
            if(!read(request,raw,max_frame)||!supported(raw,seq))return false;
            const auto op=raw.compare(0,4,"OB01")==0?word(raw,8):0;
            if(op==10&&!context.checkpointable())return false;
            native_artifacts::State candidate;
            if(op==33 && !undo_active && !native_artifacts::observe_with_journal(owned.doc,seq,candidate,journal))return false;
            if(!exchange(owned.doc,nonce,raw,result,resume&&seq==start+1,&context))return false;
            const bool success=result.compare(0,4,"OB01")==0 && word(result,8)==0;
            const bool typed_success=result.compare(0,4,"OR03")==0 && result.size()>=32 && result[28]==0;
            if(typed_success&&!journal.record(owned.doc,seq,raw))return false;
            if(success) {
                if(op==33) {undo_state=std::move(candidate);undo_active=true;}
                if(op==34) {if(!undo_active)return false;undo_active=false;}
                if(op==35) {
                    native_artifacts::State restored;
                    if(!undo_active||!native_artifacts::observe_with_journal(owned.doc,seq,restored,journal)||!undo_state.equal(restored))return false;
                    undo_active=false;
                }
                if(op==10) {
                    native_artifacts::State saved;
                    if(undo_active||!native_artifacts::save_verified(owned.doc,directory,seq,journal)||
                       !native_artifacts::observe_with_journal(owned.doc,seq,saved,journal)||
                       !publish(directory/"scene.state",native_artifacts::encode_state(saved)))return false;
                }
                if(op==36 && !native_artifacts::preview_verified(owned.doc,directory,seq,word(raw,12),word(raw,16),word(raw,20)))return false;
            }
            if(!undo_active&&(success||typed_success)&&!journal.verify(owned.doc,seq))return false;
            if(!publish(directory/(std::to_string(seq)+".response"),result))return false;
            if(success && op==10)return publish(directory/"closed","OBN1 "+nonce);
            ++seq;
            deadline=Clock::now()+std::chrono::minutes(5);
            // Uncertain native responses must never be followed by another
            // request on the same owned document.
            if((result.compare(0,4,"OB01")==0 && word(result,8)==static_cast<std::uint32_t>(wire::Code::uncertain)) ||
               (result.compare(0,4,"OR03")==0 && result.size()>=32 &&
                (static_cast<unsigned char>(result[28])==1 || static_cast<unsigned char>(result[28])==4)))return false;
        }
        return publish(directory/"closed","OBN1 "+nonce);
    } catch(...) {return false;}
}
}
