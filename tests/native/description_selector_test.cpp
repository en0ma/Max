#include "omni_description_selector.h"
#include <cassert>
int main(){
    using namespace omni::external::description_selector;
    Query named;
    assert(named.parse("ident:ID_BASEOBJECT_REL_POSITION"));
    assert(named.index==-1&&named.ident=="ID_BASEOBJECT_REL_POSITION");
    Query at;
    assert(at.parse("identifier_at:4095")&&at.index==4095&&at.ident.empty());
    for(auto invalid:{"identifier_at:","identifier_at:4096","identifier_at:-1","identifier_at:1a",
                      "ident:","ident:1","ident:bad/path","ident:bad|path","UNKNOWN"})
        assert(!Query{}.parse(invalid));
    assert(Query{}.parse("ident:"+std::string(88,'A')));
    assert(!Query{}.parse("ident:"+std::string(89,'A')));
}
