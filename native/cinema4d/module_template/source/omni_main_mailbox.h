#pragma once
#include "omni_scratch_wire.h"
#include <mutex>

namespace omni {
namespace wire {
struct Batch {
    std::array<Request,8> frames{};
    std::size_t count=0;
};
// Optional bounded native numeric payload. It travels with the same mailbox
// result as its sequence/status header, never as a native pointer.
struct NumericPayload {
    std::array<std::uint8_t,96> bytes{};
    std::size_t size=0;
};
struct BatchResult {
    std::array<Response,8> frames{};
    std::array<NumericPayload,8> payloads{};
    std::size_t count=0;
    bool completed=false;
};
enum class MailStatus { ok, busy, invalid, closed, wrong_thread, not_ready, stale };
enum class MailState { idle, queued, running, ready, closed };
// One bounded batch in flight, no callbacks or host objects under the lock.
// Construct on the host owner thread. Closing never waits for another thread.
// The embedding owner must quiesce producers before destroying the mailbox.
class Mailbox {
    std::mutex mutex;
    std::thread::id owner=std::this_thread::get_id();
    MailState state=MailState::idle;
    std::uint64_t ticket=0;
    Batch batch{};
    BatchResult result{};
public:
    MailStatus submit(const Batch& in,std::uint64_t& out) {
        out=0;
        if(!in.count || in.count>in.frames.size()) return MailStatus::invalid;
        std::lock_guard<std::mutex> lock(mutex);
        if(state==MailState::closed) return MailStatus::closed;
        if(state!=MailState::idle) return MailStatus::busy;
        if(ticket==UINT64_MAX) return MailStatus::closed;
        ++ticket;
        batch=in;
        out=ticket;
        state=MailState::queued;
        return MailStatus::ok;
    }
    MailStatus take(std::uint64_t& out,Batch& in) {
        out=0;
        if(std::this_thread::get_id()!=owner) return MailStatus::wrong_thread;
        std::lock_guard<std::mutex> lock(mutex);
        if(state==MailState::closed) return MailStatus::closed;
        if(state!=MailState::queued) return MailStatus::not_ready;
        out=ticket;
        in=batch;
        state=MailState::running;
        return MailStatus::ok;
    }
    MailStatus complete(std::uint64_t id,const BatchResult& out) {
        if(std::this_thread::get_id()!=owner) return MailStatus::wrong_thread;
        std::lock_guard<std::mutex> lock(mutex);
        if(state==MailState::closed) return MailStatus::closed;
        if(id!=ticket || state!=MailState::running) return MailStatus::stale;
        if(out.count>batch.count || (out.completed && out.count!=batch.count)) return MailStatus::invalid;
        for(std::size_t i=0;i<out.payloads.size();++i) {
            const auto size=out.payloads[i].size;
            if(size>out.payloads[i].bytes.size() || size%8 || (i>=out.count && size))
                return MailStatus::invalid;
            if(size && (read_u32(out.frames[i],8)!=static_cast<std::uint32_t>(Code::ok) ||
                        read_u32(out.frames[i],12)!=size/8 || read_u32(out.frames[i],16) || read_u32(out.frames[i],20)))
                return MailStatus::invalid;
        }
        result=out;
        state=MailState::ready;
        return MailStatus::ok;
    }
    MailStatus collect(std::uint64_t id,BatchResult& out) {
        std::lock_guard<std::mutex> lock(mutex);
        if(state==MailState::closed) return MailStatus::closed;
        if(!id || id!=ticket || state==MailState::idle) return MailStatus::stale;
        if(state!=MailState::ready) return MailStatus::not_ready;
        out=result;
        batch={};
        result={};
        state=MailState::idle;
        return MailStatus::ok;
    }
    MailStatus close() {
        if(std::this_thread::get_id()!=owner) return MailStatus::wrong_thread;
        std::lock_guard<std::mutex> lock(mutex);
        if(state==MailState::running) return MailStatus::busy;
        state=MailState::closed;
        batch={};
        result={};
        return MailStatus::ok;
    }
};
}
}
