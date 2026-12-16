#pragma once
#if OMNI_GRAPH_AVAILABLE
// Included inside the external owner implementation, after Scope/near.
// Maxon graph references are owner-local and never serialized as addresses.
namespace omni::external {
class GraphOwner {
    struct Lease {
        std::uint32_t id=0;
        std::uint32_t material=0;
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
    struct Connection {
        std::uint32_t material=0;
        std::string space;
        maxon::NodePath source;
        maxon::NodePath target;
        maxon::Wires wires;
    };
    struct CreatedGraph {
        std::uint32_t material=0;
        std::string space;
    };
    struct CreatedNode {
        std::uint32_t material=0;
        std::string space;
        maxon::NodePath path;
        maxon::IdAndVersion asset;
    };
    struct RemovedNode {
        std::uint32_t material=0;
        std::string space;
        maxon::NodePath path;
    };
    struct GroupedNode {
        std::uint32_t material=0;
        std::string space;
        maxon::NodePath path;
        std::vector<maxon::InternedId> children;
    };
    std::vector<RemovedNode> removed_nodes;
    std::vector<GroupedNode> grouped_nodes;
    std::vector<CreatedGraph> created_graphs;
    std::vector<CreatedNode> created_nodes;
    std::vector<Lease> leases;
    std::vector<Edit> edits;
    std::vector<Connection> connections;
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
    static bool below(const maxon::NodePath& path,const maxon::NodePath& root){
        if(path.GetCount()<root.GetCount())return false;
        for(maxon::Int i=0;i<root.GetCount();++i)if(path[i]!=root[i])return false;
        return true;
    }
    template<class Journal>
    static bool same_graph(const Journal& entry,const Lease& lease){
        return entry.material==lease.material&&entry.space==lease.space;
    }
    static bool relocate(maxon::NodePath& path,const std::vector<maxon::NodePath>& old_paths,const std::vector<maxon::NodePath>& new_paths){
        for(std::size_t i=0;i<old_paths.size();++i)if(below(path,old_paths[i])){
            auto result=new_paths[i]+path.Slice(old_paths[i].GetCount());
            if(result==maxon::FAILED)return false;
            path=result.GetValue();return true;
        }
        return true;
    }
    static bool selected_path(const maxon::NodePath& path,const std::vector<maxon::NodePath>& roots){
        for(const auto& root:roots)if(below(path,root))return true;
        return false;
    }
    // A crossing wire can be rerouted by the SDK via new group interface
    // ports. Do not claim direct endpoint equivalence until that route can
    // be independently traced. Internal wires and defaults are remapped.
    bool can_group(const Lease& lease,const std::vector<maxon::NodePath>& roots)const{
        for(const auto& wire:connections)if(same_graph(wire,lease)&&
            selected_path(wire.source,roots)!=selected_path(wire.target,roots))return false;
        return true;
    }
    bool remap_group(const Lease& lease,const std::vector<maxon::NodePath>& old_paths,const std::vector<maxon::NodePath>& new_paths,
                     const maxon::NodePath& parent,const maxon::InternedId& group_id,const std::vector<maxon::InternedId>& children){
        for(auto& e:edits)if(same_graph(e,lease)&&!relocate(e.path,old_paths,new_paths))return false;
        for(auto& e:created_nodes)if(same_graph(e,lease)&&!relocate(e.path,old_paths,new_paths))return false;
        for(auto& e:removed_nodes)if(same_graph(e,lease)&&!relocate(e.path,old_paths,new_paths))return false;
        for(auto& e:connections)if(same_graph(e,lease)&&(!relocate(e.source,old_paths,new_paths)||!relocate(e.target,old_paths,new_paths)))return false;
        for(auto& e:grouped_nodes)if(same_graph(e,lease)){
            if(e.path==parent){
                bool affected=false;
                for(const auto& child:children){
                    auto item=std::find(e.children.begin(),e.children.end(),child);
                    if(item!=e.children.end()){e.children.erase(item);affected=true;}
                }
                if(affected)e.children.push_back(group_id);
            }
            if(!relocate(e.path,old_paths,new_paths))return false;
        }
        return true;
    }
    void forget_subtree(const Lease& lease,const maxon::NodePath& path,const maxon::NodePath& parent,const maxon::InternedId& id){
        auto remove=[&](const auto& e){return same_graph(e,lease)&&below(e.path,path);};
        edits.erase(std::remove_if(edits.begin(),edits.end(),remove),edits.end());
        created_nodes.erase(std::remove_if(created_nodes.begin(),created_nodes.end(),remove),created_nodes.end());
        removed_nodes.erase(std::remove_if(removed_nodes.begin(),removed_nodes.end(),remove),removed_nodes.end());
        grouped_nodes.erase(std::remove_if(grouped_nodes.begin(),grouped_nodes.end(),remove),grouped_nodes.end());
        connections.erase(std::remove_if(connections.begin(),connections.end(),[&](const Connection& e){
            return same_graph(e,lease)&&(below(e.source,path)||below(e.target,path));
        }),connections.end());
        for(auto& group:grouped_nodes)if(same_graph(group,lease)&&group.path==parent)
            group.children.erase(std::remove(group.children.begin(),group.children.end(),id),group.children.end());
    }
    static bool valid_id(const std::string& value){
        if(value.empty())return false;
        for(unsigned char c:value)
            if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='.'||c=='_'||c=='-'||c=='@'))return false;
        return true;
    }
    static bool first_asset(maxon::nodes::NodesGraphModelRef& graph,const maxon::GraphNode& node,maxon::IdAndVersion& asset){
        bool found=false;
        auto result=graph.GetAllAssetIds(node,[&](const maxon::IdAndVersion& value)->maxon::Result<maxon::Bool>{
            asset=value;
            found=true;
            return false;
        });
        return result!=maxon::FAILED&&found;
    }
    static bool explicit_value_wire(const maxon::Wires& wires){
        return wires.value==maxon::WIRE_MODE::NORMAL||wires.value==maxon::WIRE_MODE::MIN||wires.value==maxon::WIRE_MODE::MAX;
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
    bool references(std::uint32_t id)const{
        for(const auto& x:edits)if(x.material==id)return true;
        for(const auto& x:connections)if(x.material==id)return true;
        for(const auto& x:created_graphs)if(x.material==id)return true;
        for(const auto& x:created_nodes)if(x.material==id)return true;
        for(const auto& x:removed_nodes)if(x.material==id)return true;
        for(const auto& x:grouped_nodes)if(x.material==id)return true;
        return false;
    }
    bool verify(const Scope& scope)const{
        for(const auto& entry:removed_nodes){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,entry.material,entry.space,graph)||graph.GetNode(entry.path,false).IsValid())return false;
        }
        for(const auto& entry:grouped_nodes){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,entry.material,entry.space,graph))return false;
            const auto group=graph.GetNode(entry.path,false);
            if(!group.IsValid()||group.GetKind()!=maxon::NODE_KIND::NODE)return false;
            for(const auto& child:entry.children){
                auto found=group.FindChild(child);
                if(found==maxon::FAILED||!found.GetValue().IsValid()||found.GetValue().GetKind()!=maxon::NODE_KIND::NODE)return false;
            }
        }
        for(const auto& entry:created_graphs){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,entry.material,entry.space,graph)||!graph.GetViewRoot().IsValid())return false;
        }
        for(const auto& entry:created_nodes){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,entry.material,entry.space,graph))return false;
            const auto node=graph.GetNode(entry.path,false);
            maxon::IdAndVersion actual;
            if(!node.IsValid()||node.GetKind()!=maxon::NODE_KIND::NODE||
                !first_asset(graph,node,actual)||actual!=entry.asset)return false;
        }
        for(const auto& edit:edits){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,edit.material,edit.space,graph))return false;
            const auto node=graph.GetNode(edit.path,false);
            double value=0;
            if(!get_real(node,value)||!near(value,edit.value))return false;
        }
        for(const auto& connection:connections){
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,connection.material,connection.space,graph))return false;
            const auto source=graph.GetNode(connection.source,false);
            const auto target=graph.GetNode(connection.target,false);
            if(!source.IsValid()||!target.IsValid())return false;
            auto actual=source.GetWires(target);
            if(actual==maxon::FAILED||actual.GetValue()!=connection.wires)return false;
        }
        return true;
    }
    Status invoke(const Scope& scope,Method method,const typed_wire::Request& r,Result& out){
        if(method==Method::graph_create_empty){
            const auto* e=scope.get(r.receiver);
            if(!e||!e->material)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<TextValue>(r.arguments[0])||created_graphs.size()>=64)return Status::invalid_arguments;
            const auto space=std::get<TextValue>(r.arguments[0]).value;
            if(!valid_id(space))return Status::invalid_arguments;
            auto* material=static_cast<NodeMaterial*>(e->material);
            const maxon::Id space_id(space.c_str());
            if(material->HasSpace(space_id))return Status::invalid_arguments;
            invalidate();
            if(material->CreateEmptyGraph(space_id)==maxon::FAILED)return Status::failed;
            maxon::nodes::NodesGraphModelRef graph;
            if(!lookup(scope,r.receiver,space,graph)||!graph.GetViewRoot().IsValid())return Status::failed;
            created_graphs.push_back({r.receiver,space});
            out=VoidValue{};return Status::ok;
        }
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
        if(method==Method::graph_asset_at){
            if(!lease.model)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto index=std::get<std::int32_t>(r.arguments[0]);
            if(index<0||index>=65536)return Status::invalid_arguments;
            maxon::Id id;
            Int32 i=0;
            bool selected=false;
            auto result=current.GetSupportedAssets([&](const maxon::AssetDescription& asset)->maxon::Result<maxon::Bool>{
                if(i++!=index)return true;
                id=asset.GetId();selected=true;return false;
            });
            if(result==maxon::FAILED)return Status::failed;
            if(!selected){out=VoidValue{};return Status::ok;}
            return text(id.ToString(),out);
        }
        if(method==Method::graph_add_child){
            if(!lease.model)return Status::invalid_receiver;
            if(r.count!=3||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<TextValue>(r.arguments[1])||
                !valid_arg<native_call::NullValue>(r.arguments[2])||current.IsReadOnly()||created_nodes.size()>=256)return Status::invalid_arguments;
            const auto child=std::get<TextValue>(r.arguments[0]).value;
            const auto asset=std::get<TextValue>(r.arguments[1]).value;
            if(!valid_id(child)||!valid_id(asset))return Status::invalid_arguments;
            const maxon::Id child_id(child.c_str());
            const maxon::Id asset_id(asset.c_str());
            auto root=current.GetViewRoot();
            if(!root.IsValid())return Status::failed;
            auto prior=root.FindChild(child_id);
            if(prior==maxon::FAILED)return Status::failed;
            if(prior.GetValue().IsValid())return Status::invalid_arguments;
            bool supported=false;
            auto available=current.GetSupportedAssets([&](const maxon::AssetDescription& candidate)->maxon::Result<maxon::Bool>{
                if(candidate.GetId()!=asset_id)return true;
                supported=true;return false;
            });
            if(available==maxon::FAILED)return Status::failed;
            if(!supported)return Status::invalid_arguments;
            auto tx=current.BeginTransaction();
            if(tx==maxon::FAILED)return Status::failed;
            auto added=current.AddChild(child_id,asset_id,maxon::DataDictionary::DefaultValue());
            if(added==maxon::FAILED)return Status::failed;
            auto node=added.GetValue();
            if(!node.IsValid()||node.GetKind()!=maxon::NODE_KIND::NODE)return Status::failed;
            const auto path=node.GetPath();
            maxon::IdAndVersion identity;
            if(!first_asset(current,node,identity)||identity.first!=asset_id)return Status::failed;
            if(tx.GetValue().Commit()==maxon::FAILED)return Status::failed;
            auto verified=current.GetNode(path,false);
            auto found_child=current.GetViewRoot().FindChild(child_id);
            maxon::IdAndVersion observed;
            if(!verified.IsValid()||found_child==maxon::FAILED||found_child.GetValue()!=verified||
                !first_asset(current,verified,observed)||observed!=identity)return Status::failed;
            removed_nodes.erase(std::remove_if(removed_nodes.begin(),removed_nodes.end(),[&](const RemovedNode& e){return e.material==lease.material&&e.space==lease.space&&e.path==path;}),removed_nodes.end());
            created_nodes.push_back({lease.material,lease.space,path,identity});
            invalidate();
            return issue_node(lease,verified,out);
        }
        if(method==Method::graph_group){
            if(!lease.model)return Status::invalid_receiver;
            if(r.count!=3||!valid_arg<native_call::NullValue>(r.arguments[0])||!valid_arg<TextValue>(r.arguments[1])||
               !valid_arg<native_call::ResourceArray>(r.arguments[2])||current.IsReadOnly())return Status::invalid_arguments;
            const auto group_id=std::get<TextValue>(r.arguments[1]).value;
            const auto selected=std::get<native_call::ResourceArray>(r.arguments[2]);
            if(!valid_id(group_id)||selected.count==0)return Status::invalid_arguments;
            const maxon::Id id(group_id.c_str());
            maxon::GraphNode parent;
            std::array<maxon::GraphNode,native_call::ResourceArray::limit> nodes{};
            std::vector<maxon::InternedId> children;
            std::vector<maxon::NodePath> old_paths;
            for(std::size_t i=0;i<selected.count;++i){
                const Lease* item=nullptr;
                for(const auto& candidate:leases)if(candidate.id==selected.ids[i]){item=&candidate;break;}
                if(!item||item->model||item->material!=lease.material||item->space!=lease.space||item->graph!=current||
                   !item->node.IsValid()||item->node.GetKind()!=maxon::NODE_KIND::NODE||!item->node.IsInner())return Status::invalid_receiver;
                auto direct_parent=item->node.GetParent();
                if(direct_parent==maxon::FAILED||!direct_parent.GetValue().IsValid())return Status::invalid_receiver;
                if(i==0)parent=direct_parent.GetValue();
                else if(parent.GetPath()!=direct_parent.GetValue().GetPath())return Status::invalid_arguments;
                auto child=parent.FindChild(item->node.GetId());
                if(child==maxon::FAILED||child.GetValue()!=item->node)return Status::invalid_receiver;
                for(std::size_t j=0;j<i;++j)if(nodes[j]==item->node)return Status::invalid_arguments;
                nodes[i]=item->node;
                children.push_back(item->node.GetId());
                old_paths.push_back(item->node.GetPath());
            }
            auto prior=parent.FindChild(id);
            if(prior==maxon::FAILED||prior.GetValue().IsValid()||!can_group(lease,old_paths))return Status::invalid_arguments;
            const auto parent_path=parent.GetPath();
            auto view_result=current.CreateView(current.GetNodeFilter(),parent_path);
            if(view_result==maxon::FAILED)return Status::invalid_arguments;
            auto view=view_result.GetValue();
            if(view.IsReadOnly()||view.GetViewRoot().GetPath()!=parent_path)return Status::invalid_arguments;
            for(std::size_t i=0;i<selected.count;++i){
                nodes[i]=view.GetNode(old_paths[i],false);
                if(!nodes[i].IsValid())return Status::invalid_receiver;
            }
            auto tx=view.BeginTransaction();
            if(tx==maxon::FAILED)return Status::failed;
            auto grouped=view.MoveToGroup(maxon::nodes::NodeSystem(),id,
                maxon::Block<const maxon::GraphNode>(nodes.data(),static_cast<maxon::Int>(selected.count)));
            if(grouped==maxon::FAILED||!grouped.GetValue().IsValid())return Status::failed;
            const auto group_path=grouped.GetValue().GetPath();
            std::vector<maxon::NodePath> new_paths;
            for(std::size_t i=0;i<children.size();++i){
                auto child=grouped.GetValue().FindChild(children[i]);
                if(child==maxon::FAILED||!child.GetValue().IsValid()||current.GetNode(old_paths[i],false).IsValid())return Status::failed;
                new_paths.push_back(child.GetValue().GetPath());
            }
            if(tx.GetValue().Commit()==maxon::FAILED)return Status::failed;
            const auto actual=current.GetNode(group_path,false);
            if(!actual.IsValid())return Status::failed;
            if(!remap_group(lease,old_paths,new_paths,parent_path,actual.GetId(),children))return Status::failed;
            for(std::size_t i=0;i<children.size();++i){
                auto child=actual.FindChild(children[i]);
                if(child==maxon::FAILED||!child.GetValue().IsValid()||child.GetValue().GetPath()!=new_paths[i]||
                   current.GetNode(old_paths[i],false).IsValid())return Status::failed;
                removed_nodes.push_back({lease.material,lease.space,old_paths[i]});
            }
            grouped_nodes.push_back({lease.material,lease.space,group_path,std::move(children)});
            if(!verify(scope))return Status::failed;
            invalidate();
            return issue_node(lease,actual,out);
        }
        if(method==Method::graph_root){
            if(!lease.model)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return issue_node(lease,current.GetViewRoot(),out);
        }
        if(lease.model||!lease.node.IsValid())return Status::invalid_receiver;
        auto node=current.GetNode(lease.node.GetPath(),false);
        if(!node.IsValid()||node!=lease.node)return Status::invalid_receiver;
        if(method==Method::graph_remove){
            if(r.count||current.IsReadOnly()||!node.IsInner()||node.GetKind()!=maxon::NODE_KIND::NODE||
               removed_nodes.size()>=256)return Status::invalid_arguments;
            auto parent=node.GetParent();
            if(parent==maxon::FAILED||!parent.GetValue().IsValid())return Status::invalid_receiver;
            const auto path=node.GetPath();
            const auto parent_path=parent.GetValue().GetPath();
            const auto id=node.GetId();
            auto child=parent.GetValue().FindChild(id);
            if(child==maxon::FAILED||child.GetValue()!=node)return Status::invalid_receiver;
            auto tx=current.BeginTransaction();
            if(tx==maxon::FAILED)return Status::failed;
            if(node.Remove()==maxon::FAILED||current.GetNode(path,false).IsValid())return Status::failed;
            if(tx.GetValue().Commit()==maxon::FAILED||current.GetNode(path,false).IsValid())return Status::failed;
            forget_subtree(lease,path,parent_path,id);
            removed_nodes.push_back({lease.material,lease.space,path});
            if(!verify(scope))return Status::failed;
            invalidate();out=VoidValue{};return Status::ok;
        }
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
        if(method==Method::graph_connectable||method==Method::graph_connect||method==Method::graph_wires){
            const bool connect=method==Method::graph_connect;
            if(r.count!=(connect?3u:1u)||!valid_arg<ResourceValue>(r.arguments[0]))return Status::invalid_arguments;
            if(connect&&(!valid_arg<std::int32_t>(r.arguments[1])||std::get<std::int32_t>(r.arguments[1])!=0||
                !valid_arg<bool>(r.arguments[2])||std::get<bool>(r.arguments[2])))return Status::invalid_arguments;
            const auto target_id=std::get<ResourceValue>(r.arguments[0]).id;
            const Lease* target_lease=nullptr;
            for(const auto& item:leases)if(item.id==target_id){target_lease=&item;break;}
            if(!target_lease||target_lease->model||target_lease->graph!=current||target_lease->material!=lease.material||
               target_lease->space!=lease.space||!target_lease->node.IsValid())return Status::invalid_receiver;
            const auto target=current.GetNode(target_lease->node.GetPath(),false);
            if(!target.IsValid()||target!=target_lease->node||node==target||
               node.GetKind()!=maxon::NODE_KIND::OUTPORT||target.GetKind()!=maxon::NODE_KIND::INPORT)return Status::invalid_arguments;
            if(method==Method::graph_wires){
                auto wires=node.GetWires(target);
                if(wires==maxon::FAILED)return Status::failed;
                out=std::array<std::int32_t,1>{static_cast<std::int32_t>(wires.GetValue().value)};return Status::ok;
            }
            auto can=node.IsConnectable(target);
            if(can==maxon::FAILED)return Status::failed;
            if(!connect){out=static_cast<bool>(can.GetValue());return Status::ok;}
            if(!can.GetValue()||current.IsReadOnly()||connections.size()>=256)return Status::invalid_arguments;
            auto prior=node.GetWires(target);
            if(prior==maxon::FAILED)return Status::failed;
            // Do not replace an existing wire or displace an input connection.
            if(static_cast<bool>(prior.GetValue()))return Status::invalid_arguments;
            bool occupied=false;
            auto incoming=target.GetConnections(maxon::PORT_DIR::INPUT,[&](const maxon::GraphConnection&)->maxon::Result<maxon::Bool>{occupied=true;return false;});
            if(incoming==maxon::FAILED)return Status::failed;
            if(occupied)return Status::invalid_arguments;
            const auto src_path=node.GetPath();
            const auto dst_path=target.GetPath();
            auto tx=current.BeginTransaction();
            if(tx==maxon::FAILED)return Status::failed;
            if(node.Connect(target,maxon::WIRE_MODE::CONNECT_DEFAULT,false)==maxon::FAILED)return Status::failed;
            auto actual=node.GetWires(target);
            if(actual==maxon::FAILED||!explicit_value_wire(actual.GetValue()))return Status::failed;
            if(tx.GetValue().Commit()==maxon::FAILED)return Status::failed;
            auto verified=current.GetNode(src_path,false).GetWires(current.GetNode(dst_path,false));
            if(verified==maxon::FAILED||!explicit_value_wire(verified.GetValue()))return Status::failed;
            connections.push_back({lease.material,lease.space,src_path,dst_path,verified.GetValue()});
            invalidate();out=VoidValue{};return Status::ok;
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
            if(!get_real(current.GetNode(path,false),actual)||!near(desired,actual))return Status::failed;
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
#endif
