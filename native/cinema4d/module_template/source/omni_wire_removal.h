#pragma once
#include <vector>
namespace omni::external {
// RemoveConnections operates on a whole direction. Choose an endpoint only
// if that direction contains exactly the requested connection.
template<class Path,class Wires>
struct WireRemoval {
    struct Peer {
        Path path;
        Wires wires;
        bool operator==(const Peer&)const=default;
    };
    using List=std::vector<Peer>;
    List incoming,outgoing;
    bool from_output=false;
    static bool drop(List& peers,const Path& path,const Wires& wires){
        for(auto it=peers.begin();it!=peers.end();++it){
            if(it->path!=path)continue;
            if(it->wires!=wires)return false;
            peers.erase(it);
            for(const auto& peer:peers)if(peer.path==path)return false;
            return true;
        }
        return false;
    }
    bool prepare(const Path& source,const Path& target,const Wires& wires){
        if(!drop(incoming,source,wires)||!drop(outgoing,target,wires))return false;
        from_output=!incoming.empty();
        return true;
    }
    bool selective()const{
        return !incoming.empty()&&!outgoing.empty();
    }
};
}
