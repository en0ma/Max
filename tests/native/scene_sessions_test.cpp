#include "omni_scene_sessions.h"
#include <cassert>
struct Doc {};
struct Tx { bool active=false; };
int main() {
    Doc a,b,c;
    omni::SceneSessions<Doc,Tx,3> s;
    auto* first=s.acquire(&a,"first",1,false); assert(first);
    first->sequence=1; first->transaction.active=true;
    auto* second=s.acquire(&b,"second",1,false); assert(second && !second->transaction.active);
    assert(!s.acquire(&b,"first",2,false));
    assert(!s.acquire(&a,"other",1,false));
    assert(s.acquire(&a,"first",2,false)==first);
    s.retire(*second);
    assert(!s.acquire(&b,"second",2,false));
    assert(!s.acquire(&c,"third",5,false));
    assert(s.acquire(&c,"third",5,true));
    assert(!s.acquire(&b,"fourth",1,false));
}
