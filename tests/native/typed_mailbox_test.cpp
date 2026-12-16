#include "omni_typed_mailbox.h"
#include <cassert>
using namespace omni;
using namespace omni::typed_wire;
int main() {
    std::array<std::uint8_t,32> raw{};
    put(raw,0,0x3330424f,4);put(raw,4,1,4);put(raw,24,1,4);
    Mailbox mailbox;std::uint64_t ticket=0;
    std::thread producer([&]{
        assert(mailbox.submit(raw,ticket)==MailStatus::ok);
        Frame frame;std::uint64_t id=0;
        assert(mailbox.take(id,frame)==MailStatus::wrong_thread);
        Response out;assert(mailbox.collect(ticket,out)==MailStatus::not_ready);
    });
    producer.join();
    std::uint64_t id=0;Frame frame;
    assert(mailbox.submit(raw,id)==MailStatus::busy);
    assert(mailbox.take(id,frame)==MailStatus::ok && id==ticket);
    Response response;
    auto owner=[](const Request&,native_call::Result& result) {
        result=std::array<std::int32_t,1>{7};return native_call::Status::ok;
    };
    assert(exchange(frame.view(),owner,response));
    auto wrong=response;wrong.bytes[4]=9;
    assert(mailbox.complete(id,wrong)==MailStatus::invalid);
    assert(mailbox.complete(id,response)==MailStatus::ok);
    std::thread collector([&]{
        Response out;assert(mailbox.collect(ticket,out)==MailStatus::ok && out.size==36);
        assert(mailbox.collect(ticket,out)==MailStatus::stale);
    });
    collector.join();
    assert(mailbox.close()==MailStatus::ok);
    assert(mailbox.submit(raw,id)==MailStatus::closed);
    assert(owner_exchange(raw,owner,response) && response.size==36);
}
