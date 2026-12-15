#pragma once
#include "omni_cinema_wire.h"
#include "omni_main_mailbox.h"
#include <condition_variable>
#include <chrono>
#include <string>

namespace omni {
inline wire::BatchResult execute_scratch_batch(const wire::Batch& batch) {
    wire::BatchResult result;
    if(!GeIsMainThread() || !batch.count || batch.count>batch.frames.size()) return result;
    ScratchDocumentGuard scratch;
    if(!scratch.doc) return result;
    auto* cube=BaseObject::Alloc(Ocube);
    if(!cube) return result;
    scratch.doc->InsertObject(cube,nullptr,nullptr);
    const DescID id=ConstDescID(DescLevel(PRIM_CUBE_LEN));
    ScratchCubeWrite policy{scratch.doc,id};
    wire::ScratchEndpoint<ScratchCubeWrite> endpoint(policy);
    for(std::size_t i=0;i<batch.count;++i)
        result.frames[result.count++]=endpoint.dispatch(batch.frames[i]);
    result.completed=true;
    return result;
}
// Headless c4dpy does not guarantee delivery of GUI events while a script
// runs. Exercise the same bounded mailbox and real scratch endpoint with an
// explicit owner-thread drain instead. This does NOT prove CoreMessage delivery.
template<class Execute>
inline bool headless_mailbox_exchange_with(const wire::Batch& batch,wire::BatchResult& observed,Execute execute) {
    if(!GeIsMainThread()) return false;
    wire::Mailbox mailbox;
    if(!batch.count || batch.count>batch.frames.size()) return false;
    std::mutex gate;
    std::condition_variable signal;
    bool submitted=false, owner_done=false, owner_ok=false, worker_ok=false;
    std::uint64_t ticket=0;
    std::thread producer([&]{
        std::uint64_t local=0, invalid_ticket=0;
        wire::Batch rejected;
        wire::BatchResult response;
        const bool accepted=mailbox.submit(batch,local)==wire::MailStatus::ok && local!=0;
        const bool wrong_thread=mailbox.take(invalid_ticket,rejected)==wire::MailStatus::wrong_thread;
        const bool not_ready=accepted && mailbox.collect(local,response)==wire::MailStatus::not_ready;
        {
            std::lock_guard<std::mutex> lock(gate);
            ticket=accepted && wrong_thread && not_ready ? local : 0;
            submitted=true;
        }
        signal.notify_one();
        {
            std::unique_lock<std::mutex> lock(gate);
            if(!signal.wait_for(lock,std::chrono::seconds(5),[&]{return owner_done;}) || !owner_ok)
                return;
        }
        if(mailbox.collect(local,response)!=wire::MailStatus::ok ||
            !response.completed || response.count!=batch.count) return;
        for(std::size_t i=0;i<batch.count;++i) {
            const auto& frame=response.frames[i];
            if(wire::read_u32(frame,0)!=0x3130424f ||
               wire::read_u32(frame,4)!=wire::read_u32(batch.frames[i],4) ||
               wire::read_u32(frame,8)>static_cast<std::uint32_t>(wire::Code::wrong_thread)) return;
        }
        observed=response;
        worker_ok=mailbox.collect(local,response)==wire::MailStatus::stale;
    });
    std::uint64_t expected=0;
    {
        std::unique_lock<std::mutex> lock(gate);
        if(signal.wait_for(lock,std::chrono::seconds(5),[&]{return submitted;}))
            expected=ticket;
    }
    bool drained=false;
    if(expected) {
        std::uint64_t received=0, extra=0;
        wire::Batch input;
        if(mailbox.submit(batch,extra)==wire::MailStatus::busy &&
           mailbox.take(received,input)==wire::MailStatus::ok &&
           received==expected && input.count==batch.count && input.frames==batch.frames) {
            const auto result=execute(input);
            drained=mailbox.complete(received,result)==wire::MailStatus::ok;
        }
    }
    {
        std::lock_guard<std::mutex> lock(gate);
        owner_ok=drained;
        owner_done=true;
    }
    signal.notify_one();
    producer.join();
    return drained && worker_ok && mailbox.close()==wire::MailStatus::ok;
}
inline bool headless_mailbox_exchange(const wire::Batch& batch,wire::BatchResult& observed) {
    return headless_mailbox_exchange_with(batch,observed,execute_scratch_batch);
}
inline bool headless_mailbox_roundtrip() {
    wire::Batch batch;
    batch.count=1;
    batch.frames[0]=wire::request(1,1);
    wire::BatchResult result;
    if(!headless_mailbox_exchange(batch,result)) return false;
    const auto& frame=result.frames[0];
    if(wire::read_u32(frame,8)!=static_cast<std::uint32_t>(wire::Code::ok)) return false;
    for(std::size_t i=0;i<3;++i) {
        const auto n=wire::read_u32(frame,12+4*i);
        if(n<1 || n>10000) return false;
    }
    return true;
}
// Dedicated, disposable command carrier: ASCII nonce + at most two OB01 frames.
// Authentication belongs to the loopback broker, not to this local lab command.
inline int rpc_hex(char c) {
    if(c>='0' && c<='9') return c-'0';
    if(c>='a' && c<='f') return c-'a'+10;
    return -1;
}
inline bool rpc_scratch_command(BaseDocument* doc) {
    if(!doc || !GeIsMainThread()) return false;
    auto* object=doc->GetFirstObject();
    if(!object || object->GetType()!=Ocube || object->GetNext() || object->GetDown()) return false;
    const auto name=object->GetName();
    const std::string prefix="OmniBridge RPC Challenge ";
    std::array<maxon::Char,256> bytes{};
    auto converted=name.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
    if(converted==maxon::FAILED || converted.GetValue()<0 ||
       converted.GetValue()>=static_cast<maxon::Int>(bytes.size())) return false;
    const std::string input(bytes.data(),static_cast<std::size_t>(converted.GetValue()));
    const auto offset=prefix.size()+33;
    if(input.compare(0,prefix.size(),prefix)!=0 || input.size()<offset ||
       input[prefix.size()+32]!=' ') return false;
    const auto nonce=input.substr(prefix.size(),32);
    for(char ch:nonce) if(rpc_hex(ch)<0) return false;
    const auto length=input.size()-offset;
    if(length!=2*wire::Request{}.size() && length!=4*wire::Request{}.size()) return false;
    wire::Batch batch;
    batch.count=length/(2*wire::Request{}.size());
    for(std::size_t i=0;i<batch.count;++i) {
        for(std::size_t j=0;j<batch.frames[i].size();++j) {
            const auto pos=offset+2*(i*batch.frames[i].size()+j);
            const int hi=rpc_hex(input[pos]),lo=rpc_hex(input[pos+1]);
            if(hi<0 || lo<0) return false;
            batch.frames[i][j]=static_cast<std::uint8_t>(16*hi+lo);
        }
        const auto& f=batch.frames[i];
        const std::uint32_t op=(batch.count==2 && i==0)?2:1;
        if(wire::read_u32(f,0)!=0x3130424f || wire::read_u32(f,4)!=i+1 ||
           wire::read_u32(f,8)!=op) return false;
    }
    wire::BatchResult observed;
    if(!headless_mailbox_exchange(batch,observed)) return false;
    std::string reply="OmniBridge RPC Response "+nonce+" ";
    const char hex[]="0123456789abcdef";
    for(std::size_t i=0;i<observed.count;++i) {
        for(auto b:observed.frames[i]) {
            reply+=hex[b>>4];
            reply+=hex[b&15];
        }
    }
    maxon::String receipt;
    if(receipt.SetCString(reply.c_str())==maxon::FAILED) return false;
    object->SetName(receipt);
    if(object->GetName()!=receipt) return false;
    GePrint(maxon::String("OmniBridge: external RPC native mailbox batch completed"));
    return true;
}
// City lab: one isolated null carrier, one fixed op=3 request, no external paths.
inline bool city_command(BaseDocument* doc) {
    if(!doc || !GeIsMainThread()) return false;
    auto* root=doc->GetFirstObject();
    if(!root || root->GetType()!=Onull || root->GetNext() || root->GetDown()) return false;
    const std::string prefix="OmniBridge City Challenge ";
    std::array<maxon::Char,256> bytes{};
    auto converted=root->GetName().GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
    if(converted==maxon::FAILED || converted.GetValue()<0 ||
       converted.GetValue()>=static_cast<maxon::Int>(bytes.size())) return false;
    const std::string input(bytes.data(),static_cast<std::size_t>(converted.GetValue()));
    const auto offset=prefix.size()+33;
    if(input.compare(0,prefix.size(),prefix)!=0 || input.size()!=offset+72 || input[offset-1]!=' ') return false;
    const auto nonce=input.substr(prefix.size(),32);
    for(char ch:nonce) if(rpc_hex(ch)<0) return false;
    wire::Batch batch;
    batch.count=1;
    for(std::size_t j=0;j<batch.frames[0].size();++j) {
        const int hi=rpc_hex(input[offset+2*j]),lo=rpc_hex(input[offset+2*j+1]);
        if(hi<0 || lo<0) return false;
        batch.frames[0][j]=static_cast<std::uint8_t>(16*hi+lo);
    }
    wire::BatchResult observed;
    // Only the owner callback captures scene pointers. The mailbox worker sees bytes.
    const auto execute=[&](const wire::Batch& request) {
        wire::BatchResult out;
        if(!GeIsMainThread() || request.count!=1) return out;
        const auto& f=request.frames[0];
        const auto rows=wire::read_u32(f,12),cols=wire::read_u32(f,16);
        const auto spacing=wire::read_u32(f,20),base=wire::read_u32(f,24);
        const auto variation=wire::read_u32(f,28),seed=wire::read_u32(f,32);
        if(wire::read_u32(f,0)!=0x3130424f || wire::read_u32(f,4)!=1 || wire::read_u32(f,8)!=3 ||
           rows<1 || rows>8 || cols<1 || cols>8 || spacing<100 || spacing>500 ||
           base<50 || base>500 || variation<1 || variation>500 || seed>65535) return out;
        std::uint32_t sum=0,highest=0;
        const auto width=spacing*3/5;
        const DescID id=ConstDescID(DescLevel(PRIM_CUBE_LEN));
        BaseObject* previous=nullptr;
        for(std::uint32_t i=0;i<rows*cols;++i) {
            const auto h=base+((seed+i*73+(i/cols)*19)%variation);
            auto* cube=BaseObject::Alloc(Ocube);
            if(!cube) return out;
            doc->InsertObject(cube,root,previous);
            previous=cube;
            cube->SetName(maxon::String("Building ")+maxon::String::IntToString(static_cast<Int32>(i+1)));
            const Vector size(width,h,width);
            const Vector position((i%cols)*spacing,static_cast<double>(h)/2,(i/cols)*spacing);
            if(!cube->SetParameter(id,GeData(size),DESCFLAGS_SET::NONE)) return out;
            cube->SetRelPos(position);
            GeData value;
            if(!cube->GetParameter(id,value,DESCFLAGS_GET::NONE) || value.GetType()!=DA_VECTOR) return out;
            const auto actual=value.GetVector();
            const auto pos=cube->GetRelPos();
            if(actual.x!=size.x || actual.y!=size.y || actual.z!=size.z ||
               pos.x!=position.x || pos.y!=position.y || pos.z!=position.z || cube->GetUp()!=root) return out;
            sum+=h;
            if(h>highest) highest=h;
        }
        out.frames[0]=wire::response(1,wire::Code::ok,{rows*cols,sum,highest});
        out.count=1;
        out.completed=true;
        return out;
    };
    if(!headless_mailbox_exchange_with(batch,observed,execute)) return false;
    std::string reply="OmniBridge City Response "+nonce+" ";
    const char hex[]="0123456789abcdef";
    for(auto b:observed.frames[0]) { reply+=hex[b>>4]; reply+=hex[b&15]; }
    maxon::String receipt;
    if(receipt.SetCString(reply.c_str())==maxon::FAILED) return false;
    root->SetName(receipt);
    if(root->GetName()!=receipt) return false;
    GePrint(maxon::String("OmniBridge: native city generated and verified"));
    return true;
}
// Created only by main-thread plugin code. Each batch owns a new disposable
// document; no scene pointers survive the core message callback.
inline wire::Mailbox& main_mailbox() {
    static wire::Mailbox mailbox;
    return mailbox;
}
class MainMailboxMessage final : public MessageData {
    Int32 event_id;
public:
    explicit MainMailboxMessage(Int32 id):event_id(id) {}
    Bool CoreMessage(Int32 id,const BaseContainer& data) override {
        if(id!=event_id) return true;
        if(!GeIsMainThread()) return true;
        auto& mailbox=main_mailbox();
        std::uint64_t ticket=0;
        wire::Batch batch;
        if(mailbox.take(ticket,batch)!=wire::MailStatus::ok) return true;
        const auto result=execute_scratch_batch(batch);
        if(mailbox.complete(ticket,result)!=wire::MailStatus::ok) return false;
        wire::BatchResult observed;
        if(mailbox.collect(ticket,observed)!=wire::MailStatus::ok) return false;
        // The smoke request is a read of a freshly allocated scratch cube.
        if(observed.completed && observed.count==1 &&
            wire::read_u32(observed.frames[0],8)==static_cast<std::uint32_t>(wire::Code::ok))
            GePrint(maxon::String("OmniBridge: worker-to-main-thread mailbox probe passed"));
        else
            GePrint(maxon::String("OmniBridge: worker-to-main-thread mailbox probe failed"));
        return true;
    }
};
inline bool enqueue_mailbox_smoke(Int32 event_id) {
    if(!GeIsMainThread()) return false;
    auto& mailbox=main_mailbox();
    wire::Batch batch;
    batch.count=1;
    batch.frames[0]=wire::request(1,1);
    wire::MailStatus status=wire::MailStatus::invalid;
    // Worker transfers only bytes and posts an asynchronous core event.
    // The main thread joins this short producer, never waits for the event.
    std::thread worker([&]{
        std::uint64_t ticket=0;
        status=mailbox.submit(batch,ticket);
        if(status==wire::MailStatus::ok) SpecialEventAdd(event_id);
    });
    worker.join();
    return status==wire::MailStatus::ok;
}
}
