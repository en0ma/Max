#pragma once
#include "omni_cinema_wire.h"
#include "omni_main_mailbox.h"
#include <condition_variable>
#include <chrono>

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
inline bool headless_mailbox_roundtrip() {
    if(!GeIsMainThread()) return false;
    wire::Mailbox mailbox;
    wire::Batch batch;
    batch.count=1;
    batch.frames[0]=wire::request(1,1);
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
           !response.completed || response.count!=1) return;
        const auto& frame=response.frames[0];
        if(wire::read_u32(frame,0)!=0x3130424f || wire::read_u32(frame,4)!=1 ||
           wire::read_u32(frame,8)!=static_cast<std::uint32_t>(wire::Code::ok)) return;
        for(std::size_t i=0;i<3;++i) {
            const auto n=wire::read_u32(frame,12+4*i);
            if(n<1 || n>10000) return;
        }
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
           received==expected && input.count==1 && input.frames[0]==batch.frames[0]) {
            const auto result=execute_scratch_batch(input);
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
