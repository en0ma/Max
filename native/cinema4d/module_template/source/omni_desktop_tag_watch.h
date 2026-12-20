#pragma once
// windows.h defines GetObject as a GDI alias; Cinema SDK uses this name.
#ifdef GetObject
#undef GetObject
#endif
namespace omni::desktop {
// Observe every attached tag, including hidden geometry storage. Resolve a
// weak link against current membership before touching any saved tag identity.
class TagWatch {
    struct Row {BaseLink* link;BaseTag* expected;UInt32 dirty;};
    std::vector<Row> rows;
public:
    TagWatch()=default;
    TagWatch(const TagWatch&)=delete;
    TagWatch& operator=(const TagWatch&)=delete;
    ~TagWatch(){clear();}
    void clear(){for(auto& row:rows)BaseLink::Free(row.link);rows.clear();}
    bool capture(BaseObject* object,std::size_t& budget){
        clear();
        for(auto* tag=object->GetFirstTag();tag;tag=tag->GetNext()){
            if(!budget||tag->GetObject()!=object||std::any_of(rows.begin(),rows.end(),[&](const Row& r){return r.expected==tag;})){
                clear();return false;
            }
            auto* link=BaseLink::Alloc();if(!link){clear();return false;}
            link->SetLink(tag);rows.push_back({link,tag,tag->GetDirty(DIRTYFLAGS::DATA)});--budget;
        }
        return true;
    }
    bool unchanged(BaseObject* object,BaseDocument* doc)const{
        std::size_t index=0;
        for(auto* tag=object->GetFirstTag();tag;tag=tag->GetNext()){
            if(index>=rows.size())return false;
            const auto& row=rows[index++];
            if(row.link->GetLink(doc)!=tag||row.expected!=tag||tag->GetObject()!=object||
               tag->GetDirty(DIRTYFLAGS::DATA)!=row.dirty)return false;
        }
        return index==rows.size();
    }
};
}
