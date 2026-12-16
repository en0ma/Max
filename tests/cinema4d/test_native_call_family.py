"""Credential-free direct SDK signature tests; no licensed graph/solver claim."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import contextmanager
from host.cinema4d.external_editor import ExternalEditor,Rejected
from host.cinema4d.external_owner import ExternalOwner
from host.cinema4d.agent_jobs import ExternalCheckpoints
from tests.cinema4d.test_external_editor import api,Doc,Node,Material,save

class Time:
    def __init__(self,value):self.value=value
    def Get(self):return self.value

class GraphNode:
    def __init__(self,path,graph):self.path=path;self.graph=graph
    def GetPath(self):return self.path
    def GetGraph(self):return self.graph
    def IsValid(self):return True
    def Connect(self,target):self.graph.edges=[self.path,target.path]
    def GetChildren(self):return list(self.graph.nodes.values())

class Graph:
    def __init__(self):self.nodes={}
    def GetNode(self,path):return self.nodes.get(path)
    def AddChild(self,ident,asset):
        node=GraphNode(ident,self)
        self.nodes[ident]=node
        return node
    @contextmanager
    def BeginTransaction(self):
        yield SimpleNamespace(Commit=lambda:None)

class NodeMaterial:
    def __init__(self,graph):self.graph=graph
    def GetGraph(self,space):return self.graph

class NativeCallTests(unittest.TestCase):
    def test_direct_graph_factory_time_and_leases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            doc.materials[0].graph=Graph()
            doc.materials[0].graph.nodes["existing"]=GraphNode("existing",doc.materials[0].graph)
            doc.materials[0].node_material=NodeMaterial(doc.materials[0].graph)
            doc.time=Time(0);save(doc,source)
            c4d=api();c4d.BaseTime=Time;c4d.BaseTag=lambda kind:Node(kind,"native")
            maxon=SimpleNamespace(Id=lambda v:v,NodePath=lambda v:v)
            def row(receiver,decl,method,args,result,review,*,effect="read",journal=None,call_kind="instance"):
                return dict(receiver=receiver,declaring_type=decl,method=method,arguments=args,result=result,
                    review_id=review,effect=effect,journal=journal,call_kind=call_kind)
            rows=[
                row("material","c4d.BaseMaterial","GetNodeMaterialReference",[],"resource:node_material","node_material"),
                row("node_material","c4d.NodeMaterial","GetGraph",["asset_id"],"resource:graph","graph"),
                row("graph","maxon.GraphModelInterface","GetNode",["node_path"],"resource:graph_node","node"),
                row("graph_node","maxon.GraphNode","GetPath",[],"node_path","path"),
                row("graph","maxon.GraphModelInterface","AddChild",["asset_id","asset_id"],"resource:graph_node","add",effect="write",journal="graph"),
                row("graph_node","maxon.GraphNode","GetChildren",[],"resource_array:graph_node","children"),
                row("graph_node","maxon.GraphNode","Connect",["resource:graph_node"],"void","connect",effect="write",journal="graph"),
                row("object","c4d.BaseTag","__init__",["integer"],"owned:tag","tag",effect="write",journal="tag",call_kind="constructor"),
                row("document","c4d.documents.BaseDocument","GetTime",[],"time_seconds","time"),
                row("document","c4d.documents.BaseDocument","SetTime",["time_seconds"],"void","settime",effect="write",journal="time"),
                row("document","c4d.documents.BaseDocument","ExecutePasses",["null","boolean","boolean","boolean","integer"],"boolean","eval",effect="write",journal="time")]
            guard=lambda doc,obj,args:True
            def graph_state(doc,obj):return {"nodes":sorted(obj.graph.nodes),"edges":getattr(obj.graph,"edges",[])}
            def add_expected(before,args):return {**before,"nodes":sorted(before["nodes"]+[args[0]])}
            def tag_topology(editor,obj,args,before):
                objects,materials=before;out=list(objects)
                index=next(i for i,(node,_) in enumerate(__import__("host.cinema4d.external_document",fromlist=["inventory"]).inventory(editor.doc)[0]) if node==obj)
                item=list(out[index]);item[3]=item[3]+[args[0]];out[index]=tuple(item)
                return out,materials
            reviews={
                "node_material":{"guard":guard,"result_guard":lambda doc,obj,v:v is obj.node_material},
                "graph":{"guard":guard,"result_guard":lambda doc,obj,v:v is obj.graph},
                "children":{"guard":guard,"result_guard":lambda doc,obj,v:v.graph is obj.graph},
                "node":{"guard":guard,"result_guard":lambda doc,obj,v:any(n is v for n in obj.nodes.values())},
                "path":{"guard":guard},
                "add":{"guard":lambda doc,obj,args:args[0] not in obj.nodes,"result_guard":lambda doc,obj,v:v is obj.nodes[v.path],
                       "expected":add_expected,"transaction":lambda doc,obj:obj.BeginTransaction()},
                "connect":{"guard":lambda doc,obj,args:args[0].graph is obj.graph,
                           "predict":lambda before,args,obj,native:{**before,"edges":[obj.path,native[0].path]},
                           "transaction":lambda doc,obj:obj.GetGraph().BeginTransaction()},
                "tag":{"guard":lambda doc,obj,args:args==[80],"result_guard":lambda doc,obj,v:v.GetType()==80,
                       "expected":lambda before,args:before+args,"adopt":lambda doc,obj,v:obj.InsertTag(v),"topology":tag_topology},
                "time":{"guard":guard},"settime":{"guard":guard,"expected":lambda before,args:args[0]},
                "eval":{"guard":guard,"expected":lambda before,args:before}}
            journals={"graph":{"observe":graph_state},"tag":{"observe":lambda doc,obj:[t.GetType() for t in obj.GetTags()]},
                      "time":{"observe":lambda doc,obj:obj.time.Get()}}
            options={"rules":{},"native_call_policy":rows,"resource_rules":{"native_call_reviews":reviews,"native_call_journals":journals}}
            with patch.dict("sys.modules",{"maxon":maxon}),patch.object(Material,"GetNodeMaterialReference",lambda self:self.node_material,create=True),patch.object(Doc,"GetTime",lambda self:self.time,create=True),patch.object(Doc,"SetTime",lambda self,value:setattr(self,"time",value)),patch.object(Doc,"ExecutePasses",lambda self,*args:True):
                editor=ExternalEditor.open(c4d,source,root/"out",**options)
                identity=("a"*64,"fixture","b"*64);owner=ExternalOwner(editor,identity)
                def call(name,**args):return owner.invoke(editor.by_name[name],args)
                info=call("inventory");mid=info["materials"][0]["material_id"];mesh=info["objects"][1]["object_id"];did=info["document_id"]
                def direct(method,ident,*args):
                    matches=[r for r in call("discover_sdk_methods",receiver_id=ident)["methods"] if r["method"]==method]
                    self.assertEqual(len(matches),1)
                    return owner.invoke(matches[0]["id"],{"receiver_id":ident,**{"a"+str(i):v for i,v in enumerate(args)}})
                def graph():return direct("GetGraph",direct("GetNodeMaterialReference",mid)["value"],"fixture.space")["value"]
                lease=graph();node=direct("GetNode",lease,"existing")["value"]
                self.assertEqual(direct("GetPath",node)["value"],"existing")
                call("begin_edit_transaction")
                with self.assertRaises(Rejected):call("sdk.maxon.GraphNode.GetPath",receiver_id=node)
                lease=graph()
                direct("AddChild",lease,"second","asset")
                with self.assertRaises(Rejected):call("sdk.maxon.GraphModelInterface.GetNode",receiver_id=lease,a0="existing")
                lease=graph();a=direct("GetNode",lease,"existing")["value"];b=direct("GetNode",lease,"second")["value"]
                self.assertEqual(len(direct("GetChildren",a)["value"]),2)
                direct("Connect",a,b)
                with self.assertRaises(Rejected):direct("__init__",mesh,99)
                direct("__init__",mesh,80)
                direct("SetTime",did,2.0)
                self.assertTrue(direct("ExecutePasses",did,None,True,True,True,0)["value"])
                self.assertEqual(direct("GetTime",did)["value"],2)
                call("commit_edit_transaction")
                cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="direct-v1",editor_options=options)
                restored=cp.restore(cp.save(editor))
                self.assertEqual(restored.doc.materials[0].graph.edges,["existing","second"])
                self.assertEqual(restored.doc.time.Get(),2)
                self.assertEqual(restored.locate(mesh).GetTags()[0].GetType(),80)
                call("begin_edit_transaction");direct("SetTime",did,3.0);call("rollback_edit_transaction")
                self.assertEqual(direct("GetTime",did)["value"],2)
                owner.close()

    def test_documented_policies_compile_as_direct_signatures_only(self):
        from host.cinema4d.native_review_policies import graph_signatures,evaluation_signatures,compose_policies
        from capability_registry.external_catalog import contracts
        c4d=api();c4d.BUILDFLAGS_NONE=0
        with patch.dict("sys.modules",{"maxon":SimpleNamespace()}):
            options=compose_policies(graph_signatures("fixture.space",["fixture.asset"],revision="v1"),
                evaluation_signatures(c4d,revision="v1"))
        rows=contracts(call_policy=options["native_call_policy"])
        extensions=[row for row in rows if row.get("native_call_family")]
        self.assertEqual(len(extensions),len(options["native_call_policy"]))
        self.assertTrue(all(row["kind"]=="native_signature" and row["runtime_enabled"] is False for row in extensions))
        self.assertEqual(next(r for r in extensions if r["method"]=="Connect")["arguments"],["resource:graph_node"])
        self.assertEqual(next(r for r in extensions if r["method"]=="ExecutePasses")["arguments"],["null","boolean","boolean","boolean","integer"])
        self.assertEqual(len({r["id"] for r in extensions}),len(extensions))

    def test_direct_owned_object_factory_returns_nonrecycled_durable_identity(self):
        from host.cinema4d.external_document import inventory
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();c4d.BaseObject=lambda kind:Node(kind,"allocated")
            row=dict(receiver="document",declaring_type="c4d.BaseObject",method="__init__",
                arguments=["integer"],result="owned:object",call_kind="constructor",effect="write",
                review_id="allocate",journal="objects")
            def predict_topology(editor,doc,args,before):
                objects,materials=before
                return [(1,0,args[0],[],0)]+[(i+1,parent+1 if parent else 0,kind,tags,tracks)
                    for i,parent,kind,tags,tracks in objects],materials
            reviews={"allocate":{"guard":lambda doc,obj,args:obj is doc and args==[42],
                "result_guard":lambda doc,obj,value:value.GetType()==42 and value.GetDown() is None,
                "adopt":lambda doc,obj,value:doc.InsertObject(value),
                "expected":lambda before,args:args+before,"topology":predict_topology}}
            journals={"objects":{"observe":lambda doc,obj:[r["type"] for _,r in inventory(doc)[0]]}}
            options={"rules":{},"native_call_policy":[row],"resource_rules":{"native_call_reviews":reviews,"native_call_journals":journals}}
            editor=ExternalEditor.open(c4d,source,root/"out",**options)
            identity=("a"*64,"fixture","b"*64);owner=ExternalOwner(editor,identity)
            def call(name,**args):return owner.invoke(editor.by_name[name],args)
            did=call("inventory")["document_id"]
            original_ids=[r["object_id"] for r in call("inventory")["objects"]]
            def allocate():return call("sdk.c4d.BaseObject.__init__",receiver_id=did,a0=42)["value"]
            call("begin_edit_transaction")
            first=allocate()
            self.assertEqual([r["object_id"] for r in call("inventory")["objects"]],[first]+original_ids)
            call("rollback_edit_transaction")
            with self.assertRaises(Rejected):call("sdk.object.GetRelPos",receiver_id=first)
            call("begin_edit_transaction")
            second=allocate()
            self.assertNotEqual(second,first)
            call("commit_edit_transaction")
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="owned-v1",editor_options=options)
            restored=cp.restore(cp.save(editor))
            self.assertEqual(restored.locate(second).GetType(),42)
            self.assertEqual([r["object_id"] for r in restored.describe()["objects"]],[second]+original_ids)
            owner.close()
