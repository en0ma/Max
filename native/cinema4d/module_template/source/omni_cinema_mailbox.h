#pragma once
#include "omni_cinema_wire.h"
#include "omni_main_mailbox.h"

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
