#pragma once
// Included inside the external owner implementation, after Scope/near.
// Maxon graph references are owner-local and never serialized as addresses.
namespace omni::external {
class GraphOwner {
    struct Lease {
        std::uint32_t id=0,material=0;
        std::string space;
        maxon::nodes::NodesGraphModelRef graph;
        maxon::GraphNode node;
        bool model=false;
    };
    struct Edit {
        std::uint32_t material=0;
        std::string space;
        maxon::NodePath path;
        double value=0;
    };
    std::vector<Lease> leases;
    std::vector<Edit> edits;
    std::uint32_t next=0x80000000u;
    static bool lookup(const Scope& scope,std::uint32_t id,const std::string& space,maxon::nodes::NodesGraphModelRef& out){
        const auto* e=scope.get(id);
        if(!e||!e->material||!e->material->IsNodeBased()||space.empty())return false;
        auto* material=static_cast<NodeMaterial*>(e->material);
        const maxon::Id space_id(space.c_str());
        if(!material->HasSpace(space_id))return false;
        auto graph=material->GetGraph(space_id);
        if(graph==maxon::FAILED)return false;
        out=graph.GetValue();return true;
    }
    Status issue(Lease lease,Result& out){
        if(leases.size()>=512||next==UINT32_MAX)return Status::failed;
        lease.id=++next;out=ResourceValue{lease.id};
        leases.push_back(std::move(lease));return Status::ok;
    }
    Status issue_node(const Lease& parent,const maxon::GraphNode& node,Result& out){
        if(!node.IsValid()){out=ResourceValue{};return Status::ok;}
        Lease lease=parent;lease.model=false;lease.node=node;
        return issue(std::move(lease),out);
    }
    static bool get_real(const maxon::GraphNode& node,double& value){
        if(!node.IsValid()||node.GetKind()!=maxon::NODE_KIND::INPORT)return false;
        const maxon::Float64 sentinel=std::numeric_limits<double>::quiet_NaN();
        auto result=node.GetDefaultValue<maxon::Float64>(sentinel);
        if(result==maxon::FAILED)return false;
        value=result.GetValue();return std::isfinite(value);
    }
    static Status text(const maxon::String& name,Result& out){
        std::array<maxon::Char,TextValue::max_size+1> bytes{};
        auto converted=name.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
        if(converted==maxon::FAILED||converted.GetValue()<0||converted.GetValue()>static_cast<maxon::Int>(TextValue::max_size))return Status::invalid_arguments;
        TextValue value{std::string(bytes.data(),static_cast<std::size_t>(converted.GetValue()))};
        if(!native_call::valid_text(value))return Status::invalid_arguments;
        out=std::move(value);return Status::ok;
    }
public:
    void invalidate(){leases.clear();}
    bool verify(const Scope& scope)const{
        for(const auto& edit:edits){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,edit.material,edit.space,graph))return false;
            const auto node=graph.GetNode(edit.path);
            double value=0;
            if(!get_real(node,value)||!near(value,edit.value))return false;
        }
        return true;
    }
    Status invoke(const Scope& scope,Method method,const typed_wire::Request& r,Result& out){
        if(method==Method::get_graph){
            if(r.count!=1||!valid_arg<TextValue>(r.arguments[0]))return Status::invalid_arguments;
            Lease lease;lease.material=r.receiver;lease.space=std::get<TextValue>(r.arguments[0]).value;lease.model=true;
            if(!lookup(scope,lease.material,lease.space,lease.graph))return Status::invalid_receiver;
            return issue(std::move(lease),out);
        }
        const Lease* found=nullptr;
        for(const auto& lease:leases)if(lease.id==r.receiver){found=&lease;break;}
        if(!found)return Status::invalid_receiver;
        Lease lease=*found;
        maxon::nodes::NodesGraphModelRef current;
        if(!lookup(scope,lease.material,lease.space,current)||current!=lease.graph)return Status::invalid_receiver;
        if(method==Method::graph_root){
            if(!lease.model)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return issue_node(lease,current.GetViewRoot(),out);
        }
        if(lease.model||!lease.node.IsValid())return Status::invalid_receiver;
        auto node=current.GetNode(lease.node.GetPath());
        if(!node.IsValid()||node!=lease.node)return Status::invalid_receiver;
        if(method==Method::graph_find){
            if(r.count!=1||!valid_arg<TextValue>(r.arguments[0]))return Status::invalid_arguments;
            auto child=node.FindChild(maxon::Id(std::get<TextValue>(r.arguments[0]).value.c_str()));
            if(child==maxon::FAILED)return Status::invalid_arguments;
            return issue_node(lease,child.GetValue(),out);
        }
        if(method==Method::graph_ports){
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto dir=std::get<std::int32_t>(r.arguments[0]);
            if(dir!=0&&dir!=1)return Status::invalid_arguments;
            auto ports=node.GetPortList(dir==0?maxon::PORT_DIR::INPUT:maxon::PORT_DIR::OUTPUT);
            if(ports==maxon::FAILED)return Status::invalid_arguments;
            return issue_node(lease,ports.GetValue(),out);
        }
        if(method==Method::graph_child_at){
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto index=std::get<std::int32_t>(r.arguments[0]);
            if(index<0||index>=512)return Status::invalid_arguments;
            maxon::GraphNode selected;int i=0;
            auto result=node.GetChildren([&](const maxon::GraphNode& child)->maxon::Result<maxon::Bool>{
                if(i++==index){selected=child;return false;}return true;
            });
            if(result==maxon::FAILED)return Status::failed;
            return issue_node(lease,selected,out);
        }
        if(method==Method::graph_set_real){
            if(r.count!=1||!valid_arg<double>(r.arguments[0])||current.IsReadOnly())return Status::invalid_arguments;
            const double desired=std::get<double>(r.arguments[0]);double prior=0;
            if(std::abs(desired)>1e9||!get_real(node,prior)||edits.size()>=256)return Status::invalid_arguments;
            auto tx=current.BeginTransaction();
            if(tx==maxon::FAILED)return Status::failed;
            auto changed=node.SetDefaultValue(maxon::Float64(desired));
            double actual=0;
            if(changed==maxon::FAILED||!get_real(node,actual)||!near(desired,actual))return Status::failed; // destructor rolls back
            if(tx.GetValue().Commit()==maxon::FAILED)return Status::failed;
            const auto path=node.GetPath();
            if(!get_real(current.GetNode(path),actual)||!near(desired,actual))return Status::failed;
            bool replaced=false;
            for(auto& edit:edits)if(edit.material==lease.material&&edit.space==lease.space&&edit.path==path){
                edit.value=desired;replaced=true;break;
            }
            if(!replaced)edits.push_back({lease.material,lease.space,path,desired});
            invalidate();
            out=static_cast<bool>(changed.GetValue());return Status::ok;
        }
        if(r.count)return Status::invalid_arguments;
        if(method==Method::graph_id)return text(node.GetId().ToString(),out);
        if(method==Method::graph_kind){out=std::array<std::int32_t,1>{static_cast<std::int32_t>(node.GetKind())};return Status::ok;}
        if(method==Method::graph_get_real){
            double value=0;
            if(!get_real(node,value))return Status::invalid_arguments;
            out=std::array<double,1>{value};return Status::ok;
        }
        return Status::unknown_signature;
    }
};
}
