#pragma once
namespace omni::desktop {
// Bound numeric curve snapshots also catch key edits that do not update the
// parent object's DATA counter. Unsupported nonnumeric payloads fail closed.
class TrackWatch {
    struct Row {BaseLink* link;CTrack* expected;UInt32 dirty;curve_observation::Track curve;};
    std::vector<Row> rows;
public:
    TrackWatch()=default;
    TrackWatch(const TrackWatch&)=delete;
    TrackWatch& operator=(const TrackWatch&)=delete;
    ~TrackWatch(){clear();}
    void clear(){for(auto& row:rows)BaseLink::Free(row.link);rows.clear();}
    bool capture(BaseList2D* root,std::size_t& budget,std::size_t& keys){
        clear();
        for(auto* track=root->GetFirstCTrack();track;track=track->GetNext()){
            if(!budget||track->GetObject()!=root||std::any_of(rows.begin(),rows.end(),[&](const Row& r){return r.expected==track;})){clear();return false;}
            curve_observation::Track curve;
            if(!curve_observation::collect(track,curve,keys)){clear();return false;}
            auto* link=BaseLink::Alloc();if(!link){clear();return false;}
            link->SetLink(track);rows.push_back({link,track,track->GetDirty(DIRTYFLAGS::DATA),std::move(curve)});--budget;
        }
        return true;
    }
    bool unchanged(BaseList2D* root,BaseDocument* doc,std::size_t& keys)const{
        std::size_t index=0;
        for(auto* track=root->GetFirstCTrack();track;track=track->GetNext()){
            if(index>=rows.size())return false;
            const auto& row=rows[index++];
            if(row.link->GetLink(doc)!=track||row.expected!=track||track->GetObject()!=root||track->GetDirty(DIRTYFLAGS::DATA)!=row.dirty)return false;
            curve_observation::Track actual;
            if(!curve_observation::collect(track,actual,keys)||!row.curve.equal(actual))return false;
        }
        return index==rows.size();
    }
};
}
