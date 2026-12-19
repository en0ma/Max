#include "omni_main_mailbox.h"
#include <cassert>
#include <iostream>
using namespace omni::wire;
int main() {
    Mailbox box;
    Batch input;
    input.frames[0]=request(1,1);
    input.count=1;
    std::uint64_t ticket=0;
    MailStatus submitted=MailStatus::invalid;
    MailStatus wrong=MailStatus::invalid;
    std::thread producer([&]{
        submitted=box.submit(input,ticket);
        std::uint64_t id=0;
        Batch temp;
        wrong=box.take(id,temp);
    });
    producer.join();
    assert(submitted==MailStatus::ok && wrong==MailStatus::wrong_thread);
    std::uint64_t id=0;
    assert(box.submit(input,id)==MailStatus::busy);
    BatchResult result;
    assert(box.collect(ticket,result)==MailStatus::not_ready);
    Batch received;
    assert(box.take(id,received)==MailStatus::ok && id==ticket && received.frames[0]==input.frames[0]);
    assert(box.close()==MailStatus::busy);
    result.frames[0]=response(1,Code::ok,{20,30,40});
    result.count=1;
    result.completed=true;
    assert(box.complete(id+1,result)==MailStatus::stale);
    auto invalid=result;
    invalid.payloads[0].size=97;
    assert(box.complete(id,invalid)==MailStatus::invalid);
    invalid.payloads[0].size=8;
    assert(box.complete(id,invalid)==MailStatus::invalid);
    result.frames[0]=response(1,Code::ok,{1,0,0});
    result.payloads[0].size=8;
    result.payloads[0].bytes[7]=0x3f;
    assert(box.complete(id,result)==MailStatus::ok);
    BatchResult output;
    assert(box.collect(id,output)==MailStatus::ok && output.frames[0]==result.frames[0]);
    assert(output.payloads[0].size==8 && output.payloads[0].bytes==result.payloads[0].bytes);
    assert(box.collect(id,output)==MailStatus::stale);
    assert(box.submit(input,id)==MailStatus::ok && id!=ticket);
    assert(box.collect(ticket,output)==MailStatus::stale);
    assert(box.close()==MailStatus::ok);
    assert(box.take(id,received)==MailStatus::closed);
    assert(box.submit(input,id)==MailStatus::closed);
    std::cout<<"Native mailbox fixture passed: worker handoff, backpressure, completion, stale tickets, close\n";
}
