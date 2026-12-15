#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
namespace omni {
// Owner-thread-only; never dereference stored document identities. Retain
// retired nonces for this process lifetime to prevent reopening stale sessions.
template<class Document,class Transaction,std::size_t Capacity=32>
class SceneSessions {
public:
    struct Slot {
        Document* document=nullptr;
        std::string nonce;
        std::uint32_t sequence=0;
        Transaction transaction{};
        bool retired=false;
    };
private:
    std::array<Slot,Capacity> slots{};
public:
    Slot* acquire(Document* doc,const std::string& nonce,std::uint32_t seq,bool resume) {
        if(!doc || nonce.empty() || !seq) return nullptr;
        Slot* empty=nullptr;
        for(auto& slot:slots) {
            if(slot.nonce==nonce)
                return !slot.retired && slot.document==doc && !resume &&
                       seq==slot.sequence+1 ? &slot : nullptr;
            if(slot.document==doc && !slot.retired) return nullptr;
            if(slot.nonce.empty() && !empty) empty=&slot;
        }
        if(!empty || (resume?seq<=1:seq!=1)) return nullptr;
        empty->document=doc; empty->nonce=nonce; empty->sequence=seq-1;
        return empty;
    }
    void retire(Slot& slot) { slot.retired=true; slot.document=nullptr; }
};
}
