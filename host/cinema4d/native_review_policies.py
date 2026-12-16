"""Opt-in semantic reviews for documented direct SDK signatures.

These helpers install data-only contract rows and local semantic evidence
callbacks, not additional MCP operations. The embedding must independently
review the node-space/assets, host build and policy revision. No default
production admission or claim of licensed host execution.
"""
import hashlib
import json
import re
from host.cinema4d.external_editor import Rejected

def policy_builder(prefix):
    rows=[];reviews={};journals={}
    def add(receiver,declaring_type,method,arguments,result,guard,*,result_guard=None,
            journal=None,predict=None,transaction=None,result_check=None):
        token=prefix+"."+method
        rule={"guard":guard}
        for name,value in (("result_guard",result_guard),("predict",predict),("transaction",transaction),
                           ("result_check",result_check)):
            if value is not None:rule[name]=value
        if token in reviews:raise ValueError("ambiguous local review")
        reviews[token]=rule
        rows.append(dict(receiver=receiver,declaring_type=declaring_type,method=method,
            arguments=arguments,result=result,call_kind="instance",effect="read" if journal is None else "write",
            review_id=token,journal=journal))
    def options():
        return {"native_call_policy":rows,"resource_rules":{"native_call_reviews":reviews,"native_call_journals":journals}}
    return add,journals,options

def compose_policies(*policies):
    rows=[];reviews={};journals={}
    for policy in policies:
        rows.extend(policy["native_call_policy"])
        for dest,key in ((reviews,"native_call_reviews"),(journals,"native_call_journals")):
            incoming=policy["resource_rules"][key]
            if set(dest)&set(incoming):raise ValueError("duplicate native review policy")
            dest.update(incoming)
    return {"native_call_policy":rows,"resource_rules":{"native_call_reviews":reviews,"native_call_journals":journals}}

def graph_signatures(space,asset_ids,*,revision):
    """One locally reviewed existing graph space; no fixed instance vocabulary.

    The caller selects native IDs and paths through actual GraphModelInterface
    and GraphNode signatures. This policy covers explicit topology, not every
    possible port data type, group asset side effect or renderer plugin.
    """
    import maxon
    if (type(space) is not str or not space or len(space)>512 or type(revision) is not str or not revision or
        type(asset_ids) not in (list,tuple) or not 1<=len(asset_ids)<=1024 or
        any(type(x) is not str or not x or len(x)>512 for x in asset_ids)):
        raise ValueError("invalid graph review scope")
    assets=frozenset(asset_ids)
    token="graph."+hashlib.sha256(json.dumps([space,sorted(assets),revision],separators=(",",":")).encode()).hexdigest()[:24]
    add,journals,options=policy_builder(token)
    G="maxon.GraphModelInterface";N="maxon.GraphNode"
    def graph_state(graph):
        # Same explicit topology observation as the existing graph journal.
        root=graph.GetViewRoot();nodes=[];edges=[]
        for node in root.GetInnerNodes(mask=maxon.NODE_KIND.NODE,includeThis=False):
            if len(nodes)>=4096:raise Rejected("graph node observation budget")
            nodes.append([str(node.GetPath()),str(node.GetValue("net.maxon.node.attribute.assetid")[0])])
        for port in root.GetInnerNodes(mask=maxon.NODE_KIND.OUTPORT,includeThis=False):
            for target,wires in port.GetConnections(maxon.PORT_DIR.OUTPUT):
                if len(edges)>=16384:raise Rejected("graph edge observation budget")
                edges.append([str(port.GetPath()),str(target.GetPath())])
        if len({tuple(n) for n in nodes})!=len(nodes) or len({tuple(e) for e in edges})!=len(edges):
            raise Rejected("ambiguous graph topology")
        return {"nodes":sorted(nodes),"edges":sorted(edges)}
    def material_graph(material):
        nm=material.GetNodeMaterialReference()
        if not nm.HasSpace(maxon.Id(space)):raise Rejected("reviewed graph space unavailable")
        graph=nm.GetGraph(maxon.Id(space))
        if graph.IsNullValue():raise Rejected("empty reviewed graph")
        return graph
    journals[token]={"observe":lambda doc,material:graph_state(material_graph(material))}
    def graph_guard(doc,graph,args):
        return not graph.IsNullValue()
    def node_guard(doc,node,args):
        return node.IsValid()
    def graph_result(doc,graph,node):
        return node.IsValid() and node.GetGraph()==graph
    def node_result(doc,node,child):
        return child.IsValid() and child.GetGraph()==node.GetGraph()
    def material_guard(doc,material,args):
        return any(m==material for m in doc.GetMaterials())
    add("material","c4d.BaseMaterial","GetNodeMaterialReference",[],"resource:node_material",material_guard,
        result_guard=lambda doc,material,nm:nm==material.GetNodeMaterialReference())
    add("node_material","c4d.NodeMaterial","GetGraph",["asset_id"],"resource:graph",
        lambda doc,nm,args:str(args[0])==space and nm.HasSpace(args[0]),
        result_guard=lambda doc,nm,graph:not graph.IsNullValue() and graph==nm.GetGraph(maxon.Id(space)))
    add("graph",G,"GetViewRoot",[],"resource:graph_node",graph_guard,result_guard=graph_result)
    add("graph",G,"GetNode",["node_path"],"resource:graph_node",graph_guard,result_guard=graph_result)
    add("graph_node",N,"GetPath",[],"node_path",node_guard)
    add("graph_node",N,"GetId",[],"asset_id",lambda doc,node,args:node.IsValid() and not node.IsRoot())
    add("graph_node",N,"GetChildren",[],"resource_array:graph_node",node_guard,result_guard=node_result)
    for method in ("GetInputs","GetOutputs"):
        add("graph_node",N,method,[],"resource:graph_node",
            lambda doc,node,args:node.IsValid() and node.GetKind()==maxon.NODE_KIND.NODE,result_guard=node_result)
    add("graph_node",N,"FindChild",["asset_id"],"resource:graph_node",node_guard,result_guard=node_result)
    def add_guard(doc,graph,args):
        ident,asset=map(str,args)
        return graph_guard(doc,graph,args) and not graph.IsReadOnly() and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",ident) is not None and asset in assets
    def add_predict(before,args,graph,native):
        root=str(graph.GetViewRoot().GetPath())
        path=(root+"/" if root else "")+args[0]
        if any(p==path for p,a in before["nodes"]):raise Rejected("graph instance already exists")
        return {**before,"nodes":sorted(before["nodes"]+[[path,args[1]]])}
    add("graph",G,"AddChild",["asset_id","asset_id"],"resource:graph_node",add_guard,
        result_guard=graph_result,journal=token,predict=add_predict,transaction=lambda doc,graph:graph.BeginTransaction())
    def connect_guard(doc,node,args):
        target=args[0]
        return (node.IsValid() and target.IsValid() and node.GetGraph()==target.GetGraph() and
            not node.GetGraph().IsReadOnly() and node.GetKind()==maxon.NODE_KIND.OUTPORT and
            target.GetKind()==maxon.NODE_KIND.INPORT and node.IsConnectable(target))
    def connect_predict(before,args,node,native):
        pair=[str(node.GetPath()),str(native[0].GetPath())]
        if pair in before["edges"] or any(b==pair[1] for a,b in before["edges"]):
            raise Rejected("reviewed connect requires an unconnected input")
        return {**before,"edges":sorted(before["edges"]+[pair])}
    add("graph_node",N,"Connect",["resource:graph_node"],"void",connect_guard,
        journal=token,predict=connect_predict,transaction=lambda doc,node:node.GetGraph().BeginTransaction())
    def disconnect_guard(doc,node,args):
        return (node.IsValid() and not node.GetGraph().IsReadOnly() and
            (node.GetKind(),args[0]) in ((maxon.NODE_KIND.INPORT,maxon.PORT_DIR.INPUT),
                                      (maxon.NODE_KIND.OUTPORT,maxon.PORT_DIR.OUTPUT)))
    def disconnect_predict(before,args,node,native):
        path=str(node.GetPath());index=1 if args[0]=="INPUT" else 0
        return {**before,"edges":[edge for edge in before["edges"] if edge[index]!=path]}
    add("graph_node",N,"RemoveConnections",["port_direction","wire_mask"],"void",disconnect_guard,
        journal=token,predict=disconnect_predict,transaction=lambda doc,node:node.GetGraph().BeginTransaction())
    def remove_guard(doc,node,args):
        return node.IsValid() and not node.IsRoot() and not node.GetGraph().IsReadOnly() and node.GetKind()==maxon.NODE_KIND.NODE
    def remove_predict(before,args,node,native):
        path=str(node.GetPath())
        if not any(p==path and asset in assets for p,asset in before["nodes"]):
            raise Rejected("unreviewed node removal")
        # Only a reviewed leaf with no connected descendants may be removed.
        if any(p.startswith(path+"/") for p,a in before["nodes"]) or any(
            endpoint==path or endpoint.startswith(path+"/") for edge in before["edges"] for endpoint in edge):
            raise Rejected("disconnect node before removal; nested groups require separate review")
        return {**before,"nodes":[n for n in before["nodes"] if n[0]!=path]}
    add("graph_node",N,"Remove",[],"void",remove_guard,
        journal=token,predict=remove_predict,transaction=lambda doc,node:node.GetGraph().BeginTransaction())
    return options()

def evaluation_signatures(c4d,*,revision):
    """Document timeline, evaluation and borrowed cache signatures.

    ExecutePasses does not prove solver reset, bake or cache persistence.
    Cache leases must be reacquired after every mutation/evaluation.
    """
    if type(revision) is not str or not revision:raise ValueError("review revision required")
    token="evaluation."+hashlib.sha256(revision.encode()).hexdigest()[:24]
    add,journals,options=policy_builder(token)
    D="c4d.documents.BaseDocument";O="c4d.BaseObject"
    def doc_guard(doc,receiver,args):return receiver is doc and 1<=doc.GetFps()<=1000
    journals[token]={"observe":lambda doc,receiver:receiver.GetTime().Get()}
    add("document",D,"GetTime",[],"time_seconds",doc_guard)
    add("document",D,"SetTime",["time_seconds"],"void",
        lambda doc,receiver,args:doc_guard(doc,receiver,args) and abs(args[0].Get())*doc.GetFps()<=100000,
        journal=token,predict=lambda before,args,receiver,native:args[0])
    add("document",D,"ExecutePasses",["null","boolean","boolean","boolean","integer"],"boolean",
        lambda doc,receiver,args:doc_guard(doc,receiver,args) and args[0] is None and args[-1]==c4d.BUILDFLAGS_NONE,
        journal=token,predict=lambda before,args,receiver,native:before,result_check=lambda value:value is True)
    def source_guard(doc,receiver,args):return receiver.GetDocument()==doc
    for method in ("GetCache","GetDeformCache"):
        # Exact getter is re-invoked at each lease resolution. No pointer,
        # persistent cache ID or inferred source-object ownership escapes.
        def result_guard(doc,receiver,value,method=method):
            return value!=receiver and value==getattr(receiver,method)() and isinstance(value,c4d.BaseObject)
        add("object",O,method,[],"resource:cache",source_guard,result_guard=result_guard)
    add("cache",O,"GetMg",[],"matrix",lambda doc,receiver,args:isinstance(receiver,c4d.BaseObject))
    add("cache","c4d.PointObject","GetPointCount",[],"integer",
        lambda doc,receiver,args:isinstance(receiver,c4d.PointObject))
    add("cache","c4d.PointObject","GetAllPoints",[],"vector_array",
        lambda doc,receiver,args:isinstance(receiver,c4d.PointObject) and 0<=receiver.GetPointCount()<=4096)
    return options()
