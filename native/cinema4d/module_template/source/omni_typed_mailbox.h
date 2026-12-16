#pragma once
#include "omni_typed_wire.h"
#include <mutex>
#include <thread>
namespace omni::typed_wire {
enum class MailState { idle,queued,running,ready,closed };
enum class MailStatus { ok,busy,invalid,wrong_thread,not_ready,stale,closed };
struct Frame {
    std::array<std::uint8_t,max_request> bytes{};
    std::size_t size=0;
    std::span<const std::uint8_t> view() const {return {bytes.data(),size};}
};
class Mailbox {
    std::mutex lock;
    const std::thread::id owner=std::this_thread::get_id();
    MailState state=MailState::idle;
    std::uint64_t ticket=0;
    Frame frame{};
    Response receipt{};
public:
    MailStatus submit(std::span<const std::uint8_t> bytes,std::uint64_t& id) {
        id=0;Request request;
        if(!decode(bytes,request))return MailStatus::invalid;
        std::lock_guard guard(lock);
        if(state==MailState::closed || ticket==UINT64_MAX)return MailStatus::closed;
        if(state!=MailState::idle)return MailStatus::busy;
        frame={};std::copy(bytes.begin(),bytes.end(),frame.bytes.begin());frame.size=bytes.size();
        id=++ticket;state=MailState::queued;return MailStatus::ok;
    }
    MailStatus take(std::uint64_t& id,Frame& out) {
        id=0;out={};
        if(std::this_thread::get_id()!=owner)return MailStatus::wrong_thread;
        std::lock_guard guard(lock);
        if(state==MailState::closed)return MailStatus::closed;
        if(state!=MailState::queued)return MailStatus::not_ready;
        id=ticket;out=frame;state=MailState::running;return MailStatus::ok;
    }
    MailStatus complete(std::uint64_t id,const Response& out) {
        if(std::this_thread::get_id()!=owner)return MailStatus::wrong_thread;
        std::lock_guard guard(lock);
        if(state==MailState::closed)return MailStatus::closed;
        if(id!=ticket || state!=MailState::running)return MailStatus::stale;
        if(out.size<header_size || out.size>max_response || u32(out.bytes,0)!=0x3330524f ||
           !std::equal(frame.bytes.begin()+4,frame.bytes.begin()+28,out.bytes.begin()+4) ||
           out.bytes[30] || out.bytes[31] || out.bytes[28]>4)return MailStatus::invalid;
        const auto tag=out.bytes[29];
        const std::size_t payload=tag==1?4:tag==2?8:tag==3?24:tag==4?96:0;
        if(out.bytes[28] ? (tag!=0 || out.size!=header_size) : (!payload || out.size!=header_size+payload))
            return MailStatus::invalid;
        receipt=out;state=MailState::ready;return MailStatus::ok;
    }
    MailStatus collect(std::uint64_t id,Response& out) {
        out={};std::lock_guard guard(lock);
        if(state==MailState::closed)return MailStatus::closed;
        if(!id || id!=ticket || state==MailState::idle)return MailStatus::stale;
        if(state!=MailState::ready)return MailStatus::not_ready;
        out=receipt;receipt={};frame={};state=MailState::idle;return MailStatus::ok;
    }
    MailStatus close() {
        if(std::this_thread::get_id()!=owner)return MailStatus::wrong_thread;
        std::lock_guard guard(lock);
        if(state==MailState::running)return MailStatus::busy;
        frame={};receipt={};state=MailState::closed;return MailStatus::ok;
    }
};
// Synchronous headless drain. Producers may submit/collect on another thread;
// the licensed host command itself already runs on the SDK owner thread.
template<class Owner>
inline bool owner_exchange(std::span<const std::uint8_t> raw,Owner owner,Response& response) {
    response={};Mailbox mailbox;std::uint64_t ticket=0,received=0;Frame input;Response result;
    if(mailbox.submit(raw,ticket)!=MailStatus::ok || mailbox.take(received,input)!=MailStatus::ok ||
       received!=ticket || !exchange(input.view(),owner,result) ||
       mailbox.complete(received,result)!=MailStatus::ok || mailbox.collect(ticket,response)!=MailStatus::ok)
        return false;
    return mailbox.close()==MailStatus::ok;
}
}
