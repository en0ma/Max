#include "omni_description_page.h"
#include <cassert>
using omni::external::description_selector::Page;
int main(){
    Page page;
    assert(!page.begin({{0,0}},false));
    assert(!page.begin({{0,13}},false));
    assert(!page.begin({{0,1,0}},false));
    assert(!page.begin({{65536,1}},true));
    assert(!page.begin({{0,1,-1}},true));
    assert(page.begin({{9,12}},false));
    for(int i=0;i<12;i++)assert(page.append(std::string(94,'1'),std::string(88,'a'),std::string(94,'b'),true));
    assert(page.full()&&!page.append("path","a","b",true));
    page.more();
    assert(page.buffer.values[3]==21);
    assert(page.begin({{1,3,2}},true));
    assert(page.choice(-1,Page::separator,"",true));
    assert(page.choice(12,Page::group,"",false));
    assert(page.choice(14,Page::option,"\xc3\xa9",true));
    assert(page.buffer.values==std::vector<std::int32_t>({1,1,1,-1,3,-1,2,0,12,3,-1,14,1,2,195,169}));
    assert(!page.begin({{0,9,1}},false));
    assert(page.begin({{0,8,1}},false)&&page.buffer.values[0]==2);
    for(int i=0;i<8;++i)assert(page.append(std::string(94,'1'),std::string(88,'a'),std::string(94,'b'),true,std::string(94,'2')));
    assert(page.full()&&page.buffer.values.size()<4096);
}
