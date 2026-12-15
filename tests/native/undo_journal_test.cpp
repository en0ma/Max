#include "omni_undo_journal.h"
#include <cassert>
using omni::UndoEvent;
int main() {
    omni::UndoJournal<8> j;
    assert(!j.changed());
    assert(j.needs_change(1));
    assert(j.record(1,UndoEvent::change));
    assert(!j.needs_change(1) && j.may_change(1));
    assert(j.record(1,UndoEvent::remove));
    assert(!j.may_change(1) && !j.may_create(1) && !j.may_remove(1));
    assert(!j.record(1,UndoEvent::remove));
    assert(j.record(2,UndoEvent::create));
    assert(!j.needs_change(2) && j.may_change(2));
    assert(j.record(2,UndoEvent::remove));
    assert(!j.may_remove(2));
    assert(j.record(3,UndoEvent::remove));
    assert(j.changed());
    assert(!j.may_remove(0) && !j.may_create(9));
    assert(!j.record(9,UndoEvent::change));
    j={};
    assert(!j.changed() && j.may_create(1));
}
