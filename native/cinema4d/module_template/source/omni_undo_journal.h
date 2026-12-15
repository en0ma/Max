#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

namespace omni {
// The SDK owns undo snapshots. This journal records which lifetime events
// were successfully submitted, not object pointers or SDK undo internals.
enum class UndoEvent : std::uint8_t { change=1, create=2, remove=4 };
template<std::size_t Capacity> class UndoJournal {
    std::array<std::uint8_t,Capacity> slots{};
    static constexpr std::uint8_t bit(UndoEvent e) { return static_cast<std::uint8_t>(e); }
    bool valid(std::uint32_t id) const { return id && id<=Capacity; }
public:
    bool may_change(std::uint32_t id) const { return valid(id) && !(slots[id-1]&bit(UndoEvent::remove)); }
    bool needs_change(std::uint32_t id) const { return may_change(id) && !(slots[id-1]&(bit(UndoEvent::change)|bit(UndoEvent::create))); }
    bool may_create(std::uint32_t id) const { return valid(id) && !slots[id-1]; }
    bool may_remove(std::uint32_t id) const { return may_change(id); }
    bool record(std::uint32_t id,UndoEvent event) {
        const bool allowed=event==UndoEvent::change?needs_change(id):
                           event==UndoEvent::create?may_create(id):
                           event==UndoEvent::remove?may_remove(id):false;
        if(!allowed) return false;
        slots[id-1]|=bit(event);
        return true;
    }
    bool changed() const { for(auto slot:slots) if(slot) return true; return false; }
};
}
