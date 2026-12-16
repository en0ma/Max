import copy
import pickle
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from host.cinema4d.external_editor import ExternalEditor,Rejected,validate_value,VALUE

class Vec:
    def __init__(self,x,y,z):self.x=x;self.y=y;self.z=z
class Node:
    def __init__(self,kind,name):
        self.kind=kind;self.name=name;self.pos=Vec(0,0,0);self.rot=Vec(0,0,0);self.scale=Vec(1,1,1)
        self.child=None;self.next=None;self.tags=[];self.tracks=[]
        self.parent=None;self.doc=None
    def GetName(self):return self.name
    def SetName(self,x):self.name=x
    def GetType(self):return self.kind
    def GetDocument(self):return self.doc
    def GetCache(self):return None
    def GetDeformCache(self):return None
    def GetDown(self):return self.child
    def GetUp(self):return self.parent
    def SetMg(self,m):self.pos=m.off
    def GetClone(self,flags,translator=None):
        if translator is not None:
            def clone_branch(node,parent=None):
                result=copy.copy(node); result.parent=parent; result.doc=None; result.next=None
                if node.child is not None:
                    result.child=clone_branch(node.child,result)
                    old=node.child.next; last=result.child
                    while old is not None:
                        last.next=clone_branch(old,result); last=last.next; old=old.next
                return result
            return clone_branch(self)
        clone=copy.copy(self)
        clone.child=None;clone.next=None;clone.parent=None;clone.doc=None
        clone.pos=copy.deepcopy(self.pos)
        return clone
    def Remove(self):
        owner=self.parent if self.parent is not None else self.doc
        field="child" if self.parent is not None else "root"
        first=getattr(owner,field)
        if first is self:setattr(owner,field,self.next)
        else:
            while first.next is not self:first=first.next
            first.next=self.next
        self.parent=None;self.next=None;self.doc=None
    def GetNext(self):return self.next
    def GetTags(self):return self.tags
    def InsertTag(self,tag):self.tags.append(tag)
    def GetCTracks(self):return self.tracks
    def GetRelPos(self):return self.pos
    def GetRelRot(self):return self.rot
    def GetRelScale(self):return self.scale
    def SetRelPos(self,x):self.pos=x
    def SetRelRot(self,x):self.rot=x
    def SetRelScale(self,x):self.scale=x
    def GetMg(self):return SimpleNamespace(off=self.pos,v1=Vec(1,0,0),v2=Vec(0,1,0),v3=Vec(0,0,1))
class ParameterNode(Node):
    def __init__(self,kind,fields):
        super().__init__(kind,"");self.fields=fields;self.cache=None
    def GetDescription(self,flags):
        return [(SimpleNamespace(GetBool=lambda key:False,GetString=lambda key:"fixture property"),DescriptionPath([SimpleNamespace(id=ident,dtype=dtype,creator=0)]),None)
                for ident,(dtype,value) in self.fields.items()]
    def GetEnabling(self,path):return True
    def GetParameter(self,path,flags):return self.fields[path[0].id][1]
    def SetParameter(self,path,value,flags):
        ident=path[0].id;self.fields[ident]=(self.fields[ident][0],value);return True
    def GetCache(self):return self.cache
    def Message(self,what):pass
class WeightTag(Node):
    def __init__(self):
        super().__init__(70,"weights");self.joints=[];self.weights=[];self.geom=None;self.rest=[]
    def AddJoint(self,joint):
        self.joints.append(joint);self.weights.append([]);return len(self.joints)-1
    def GetJointCount(self):return len(self.joints)
    def GetJoint(self,index,doc):return self.joints[index]
    def SetGeomMg(self,mg):self.geom=mg
    def GetGeomMg(self):return self.geom
    def CalculateBoneStates(self,index):
        self.rest=[{k:joint.GetMg() for k in ("m_bMg","m_bMi","m_oMg","m_oMi")} for joint in self.joints]
    def GetJointRestState(self,index):return self.rest[index]
    def SetWeightMap(self,index,values):self.weights[index]=list(values);return True
    def GetWeightMap(self,index,count):return list(self.weights[index])
    def WeightDirty(self):pass
    def Message(self,what):pass
class LinkList:
    def __init__(self,other=None):self.entries=list(other.entries) if other is not None else []
    def GetObjectCount(self):return len(self.entries)
    def ObjectFromIndex(self,doc,index):return self.entries[index][0]
    def GetFlags(self,index):return self.entries[index][1]
    def InsertObject(self,obj,flags):self.entries.append((obj,flags));return True
class DescriptionPath(list):
    def GetDepth(self):return len(self)
class Point(Node):
    def __init__(self,kind,name):
        super().__init__(kind,name);self.points=[Vec(0,0,0),Vec(1,0,0),Vec(1,1,0),Vec(0,1,0)]
    def GetPointCount(self):return len(self.points)
    def GetPoint(self,i):return self.points[i]
    def GetAllPoints(self):return self.points
    def SetPoint(self,i,v):self.points[i]=v
    def Message(self,x):pass
class Spline(Point):
    def __init__(self,count,kind):
        super().__init__(30,"spline");self.points=[Vec(0,0,0) for _ in range(count)]
        self.interpolation=kind;self.closed=False
    def GetInterpolationType(self):return self.interpolation
    def GetSegmentCount(self):return 0
    def IsClosed(self):return self.closed
    def SetAllPoints(self,p):self.points=list(p)
    def __setitem__(self,key,value):self.closed=value
class Polygon:
    def __init__(self,a,b,c,d):self.a=a;self.b=b;self.c=c;self.d=d
class Mesh(Point):
    def __init__(self,point_count=4,polygon_count=1):
        super().__init__(3,"original mesh");self.faces=[Polygon(0,1,2,3)]
        if (point_count,polygon_count)!=(4,1):self.ResizeObject(point_count,polygon_count)
    def GetPolygonCount(self):return len(self.faces)
    def GetPolygon(self,i):return self.faces[i]
    def GetAllPolygons(self):return self.faces
    def SetPolygon(self,i,p):self.faces[i]=p
    def SetAllPoints(self,p):self.points=list(p)
    def ResizeObject(self,p,f):
        self.points=[Vec(0,0,0) for _ in range(p)]
        self.faces=[Polygon(0,1,2,2) for _ in range(f)]
        return True
    def GetNgonCount(self):return 0
    def GetPolygonTranslationMap(self):return len(self.faces),list(range(len(self.faces)))
class Shader(Node):
    def __init__(self,kind):super().__init__(kind,"bitmap");self.path=""
    def __getitem__(self,key):return self.path
    def __setitem__(self,key,v):self.path=v
class Material(Node):
    def __init__(self):
        super().__init__(4,"material");self.color=Vec(.1,.2,.3);self.shader=None;self.link=None;self.enabled=True
    def __getitem__(self,key):return {1:self.color,61:self.link,62:self.enabled}[key]
    def __setitem__(self,key,v):setattr(self,{1:"color",61:"link",62:"enabled"}[key],v)
    def GetFirstShader(self):return self.shader
    def InsertShader(self,shader):self.shader=shader
    def Message(self,what):pass
class Texture(Node):
    def __init__(self):super().__init__(20,"texture");self.material=None;self.restriction=""
    def SetMaterial(self,material):self.material=material
    def GetMaterial(self):return self.material
    def __getitem__(self,key):return self.restriction
    def __setitem__(self,key,value):self.restriction=value
class Doc:
    def __init__(self):
        self.root=Node(999,"unknown plugin")
        self.root.child=Mesh()
        self.root.next=Node(555,"animated")
        self.root.next.tracks=[1]
        self.materials=[Material()]
        self.root.doc=self;self.root.child.doc=self;self.root.child.parent=self.root;self.root.next.doc=self
        self.render={10:1920.0,11:1080.0,12:0}
    def InsertObject(self,obj,parent=None,pred=None):
        obj.parent=parent;obj.doc=self
        if pred is not None:
            obj.next=pred.next;pred.next=obj
        elif parent is None:
            obj.next=self.root;self.root=obj
        else:
            obj.next=parent.child;parent.child=obj
    def GetActiveRenderData(self):return self.render
    def GetFirstObject(self):return self.root
    def GetMaterials(self):return self.materials
    def InsertMaterial(self,material,pred=None):
        if pred is None:self.materials.insert(0,material)
        else:self.materials.insert(self.materials.index(pred)+1,material)
    def GetFps(self):return getattr(self,"fps",30)
    def SetFps(self,fps):self.fps=fps
    def GetClone(self,flags):return copy.deepcopy(self)
    def SetTime(self,time):self.time=time
    def ExecutePasses(self,*args):return True

def save(doc,path,*args):Path(path).write_bytes(pickle.dumps(doc));return True
def load(path,*args):return pickle.loads(Path(path).read_bytes())
def api():
    return SimpleNamespace(Vector=Vec,PointObject=Point,PolygonObject=Mesh,CPolygon=Polygon,
        SplineObject=Spline,SPLINETYPE_LINEAR=0,SPLINEOBJECT_CLOSED=31,
        Mmaterial=4,MATERIAL_COLOR_COLOR=1,MATERIAL_COLOR_SHADER=61,MATERIAL_USE_COLOR=62,
        Xbitmap=60,BITMAPSHADER_FILENAME=63,BaseShader=Shader,
        Ttexture=20,TEXTURETAG_RESTRICTION=21,
        TextureTag=Texture,BaseMaterial=lambda kind:Material(),MSG_UPDATE=1,SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST=0,
        FORMAT_C4DEXPORT=0,SCENEFILTER_OBJECTS=1,SCENEFILTER_MATERIALS=2,
        COPYFLAGS_NONE=0,RDATA_XRES=10,RDATA_YRES=11,RDATA_RENDERENGINE=12,
        documents=SimpleNamespace(SaveDocument=save,LoadDocument=load))

class ExternalEditorTests(unittest.TestCase):
    def test_durable_preview_artifacts_are_verified_and_scoped(self):
        import base64
        from unittest.mock import patch
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.job_control import JobControl
        from host.cinema4d.preview import png_receipt
        from tests.cinema4d.test_preview import png
        c4d=api();c4d.Ocamera=10;c4d.BaseTime=lambda frame,fps:(frame,fps);c4d.BUILDFLAGS_NONE=0
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc();doc.InsertObject(Node(10,"camera"));save(doc,source)
            identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            camera=editor.describe()["objects"][0]["object_id"]
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            service=AgentJobs(cp);control=JobControl(service,editor)
            call={"id":"preview","capability_id":editor.by_name["render_frames"],"arguments":{"camera_id":camera,
                "first":0,"last":1,"width":64,"height":64}}
            write={"id":"write","capability_id":editor.by_name["set_transform"],"arguments":{"object_id":camera,
                "position":[1,2,3],"rotation":[0,0,0],"scale":[1,1,1]}}
            with self.assertRaisesRegex(ValueError,"read-only stage"):control.create([[call,write]])
            job=control.create([[call]])["job_id"]
            def fake_render(doc,camera,path,width,height):
                Path(path).write_bytes(png(width,height))
                return png_receipt(path,width,height)
            with patch("host.cinema4d.job_artifacts.MAX_RENDER_BYTES",1):
                with self.assertRaisesRegex(ValueError,"artifact quota"):control.advance(job,0)
            self.assertEqual(control.status(job)["status"],"interrupted")
            control.recover(job,0)
            with patch("host.cinema4d.preview.render",side_effect=fake_render):
                self.assertEqual(control.advance(job,0)["status"],"completed")
            preview=control.preview(job,"preview",1)
            self.assertEqual(base64.b64decode(preview["image_base64"]),png(64,64))
            self.assertEqual(preview["receipt"]["frame"],1)
            render=service.load(job)["results"]["preview"]
            path=cp.root/("render-"+render["render_id"])/"1.png"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):control.preview(job,"preview",1)
            with self.assertRaises(ValueError):control.preview(job,"missing",0)

    def test_native_weight_maps_joint_references_and_rollback(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        from host.cinema4d.external_owner import ExternalOwner
        c4d=api();c4d.Ojoint=71;c4d.Tweights=70;c4d.NOTOK=-1
        c4d.modules=SimpleNamespace(character=SimpleNamespace(CAWeightTag=WeightTag))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            doc.InsertObject(Node(71,"joint b"));doc.InsertObject(Node(71,"joint a"))
            save(doc,source);identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            rows=call("inventory")["objects"]
            joints=[rows[0]["object_id"],rows[1]["object_id"]]
            mesh=next(r["object_id"] for r in rows if r["name"]=="original mesh")
            args={"object_id":mesh,"joint_ids":joints,"weights":[[1.,1.,0.,0.],[0.,0.,1.,1.]]}
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("create_skin_weights",**{**args,"weights":[[1.,1.,1.,1.],[1.,1.,1.,1.]]})
            created=call("create_skin_weights",**args)
            self.assertEqual(created["joint_ids"],joints)
            with self.assertRaises(Rejected):call("delete_object",object_id=joints[0])
            call("rollback_edit_transaction")
            with self.assertRaises(Rejected):call("get_skin_weights",object_id=mesh)
            call("begin_edit_transaction")
            call("create_skin_weights",**args)
            call("commit_edit_transaction")
            call("begin_edit_transaction")
            replacement={**args,"weights":[[.5,.5,.5,.5],[.5,.5,.5,.5]]}
            self.assertEqual(call("replace_skin_weights",**replacement)["weights"],replacement["weights"])
            call("rollback_edit_transaction")
            self.assertEqual(call("get_skin_weights",object_id=mesh),created)
            call("begin_edit_transaction");call("replace_skin_weights",**replacement);call("commit_edit_transaction")
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            restored=cp.restore(cp.save(editor))
            actual=restored.invoke(restored.by_name["get_skin_weights"],{"object_id":mesh})
            self.assertEqual(actual["weights"],replacement["weights"])
            self.assertEqual(actual["joint_rest"],created["joint_rest"])
            owner.close()

    def test_native_resource_link_codec_and_deletion_guard(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        from host.cinema4d.external_owner import ExternalOwner
        c4d=api()
        for k,v in {"Omgcloner":40,"Omgplain":41,"Omgrandom":42,"CUSTOMDATATYPE_INEXCLUDE_LIST":99,
            "ID_MG_MOTIONGENERATOR_EFFECTORLIST":50,"DESCFLAGS_DESC_NONE":0,"DESCFLAGS_GET_NONE":0,
            "DESCFLAGS_SET_NONE":0,"DESC_HIDE":1,"DESC_READONLY":2,"DESC_NAME":3}.items():setattr(c4d,k,v)
        c4d.InExcludeData=LinkList
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            a=ParameterNode(40,{50:(99,LinkList())});b=ParameterNode(41,{});c=ParameterNode(42,{})
            doc.InsertObject(c);doc.InsertObject(b);doc.InsertObject(a)
            a.fields[50][1].InsertObject(b,0)
            save(doc,source)
            identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            cloner,plain,random=[r["object_id"] for r in call("inventory")["objects"][:3]]
            description=call("inspect_description",object_id=cloner)["parameters"][0]
            self.assertEqual(description["link_property"],"mograph.effectors")
            token=description["property_id"]
            base={"object_id":cloner,"parameter":token}
            self.assertEqual(call("get_resource_links",**base)["entries"],[{"object_id":plain,"flags":0}])
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("delete_object",object_id=plain)
            with self.assertRaises(Rejected):call("append_resource_link",**base,target_id=plain)
            call("append_resource_link",**base,target_id=random)
            call("rollback_edit_transaction")
            self.assertEqual(len(call("get_resource_links",**base)["entries"]),1)
            call("begin_edit_transaction")
            result=call("append_resource_link",**base,target_id=random)
            call("commit_edit_transaction")
            self.assertEqual(result["entries"],[{"object_id":plain,"flags":0},{"object_id":random,"flags":1}])
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            restored=cp.restore(cp.save(editor))
            self.assertEqual(restored.invoke(restored.by_name["get_resource_links"],base),result)
            owner.close()

    def test_bound_job_control_principal_permissions_and_cursor(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.job_control import JobControl,register
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            mesh=editor.describe()["objects"][1]["object_id"]
            step={"id":"point","capability_id":editor.by_name["sdk.point.GetPoint"],"arguments":{"receiver_id":mesh,"a0":0}}
            allowed={"effect:read","capability:"+step["capability_id"]}
            service=AgentJobs(cp,principal="client-a",permissions=allowed)
            control=JobControl(service,editor)
            self.assertEqual(cp.usage(),(0,0))
            denied={**step,"capability_id":editor.by_name["get_mesh"],"arguments":{"object_id":mesh}}
            with self.assertRaisesRegex(ValueError,"not permitted"):control.create([[denied]])
            self.assertEqual(cp.usage(),(0,0))
            state=control.create([[step]])
            key=state["job_id"]
            self.assertEqual(control.advance(key,0)["status"],"completed")
            self.assertEqual(control.advance(key,0)["outcome"],"cursor_conflict")
            self.assertEqual(control.result(key,"point")["value"],{"value":[0.,0.,0.]})
            self.assertNotIn("checkpoint",control.status(key))
            restarted=JobControl(AgentJobs(cp,principal="client-a",permissions=allowed),editor)
            self.assertEqual(restarted.status(key)["cursor"],1)
            for principal,permissions in (("client-b",allowed),("client-a",None)):
                with self.assertRaisesRegex(ValueError,"job identity mismatch"):
                    JobControl(AgentJobs(cp,principal=principal,permissions=permissions),editor).status(key)
            class Server:
                def __init__(self):self.tools={}
                def tool(self):
                    def add(fn):self.tools[fn.__name__]=fn;return fn
                    return add
            server=Server();register(server,restarted)
            self.assertEqual(set(server.tools),{"create_job","job_status","advance_job","recover_job","cancel_job","job_result","job_preview"})

    def test_generic_direct_sdk_writers_share_transaction_readback(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            mesh=call("inventory")["objects"][1]["object_id"]
            methods=call("discover_sdk_methods",receiver_id=mesh)["by_name"]
            def write(method,*args):
                return owner.invoke(methods[method],{"receiver_id":mesh,**{"a"+str(i):v for i,v in enumerate(args)}})
            with self.assertRaises(Rejected):write("SetRelPos",[1,2,3])
            call("begin_edit_transaction")
            self.assertEqual(write("SetRelPos",[1,2,3])["position"],[1,2,3])
            with self.assertRaises(Rejected):write("SetRelScale",[0,1,1])
            with self.assertRaises(Rejected):write("SetPoint",9,[0,0,0])
            with self.assertRaises(Rejected):owner.invoke(methods["GetName"],{"receiver_id":mesh,"a0":"bad"})
            call("set_transform",object_id=mesh,position=[4,5,6],rotation=[0,0,0],scale=[1,1,1])
            call("replace_mesh",object_id=mesh,points=[[0,0,0],[1,0,0],[1,1,0],[0,1,0]],polygons=[[0,1,2,3]])
            write("SetPoint",2,[5,6,7])
            with self.assertRaises(Rejected):write("SetAllPoints",[[1,2,3]])
            self.assertEqual(write("SetAllPoints",[[0,0,0],[1,0,0],[5,6,7],[0,2,0]])["points"][3],[0,2,0])
            material=call("inventory")["materials"][0]["material_id"]
            material_methods=call("discover_sdk_methods",receiver_id=material)["by_name"]
            self.assertEqual(owner.invoke(material_methods["SetName"],{"receiver_id":material,"a0":"Renamed material"}),{"name":"Renamed material"})
            write("SetName","Renamed")
            call("commit_edit_transaction")
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            restored=cp.restore(cp.save(editor))
            self.assertEqual(restored.invoke(restored.by_name["get_transform"],{"object_id":mesh})["position"],[4,5,6])
            self.assertEqual(restored.invoke(restored.by_name["get_mesh"],{"object_id":mesh})["points"][2],[5,6,7])
            self.assertEqual(restored.invoke(restored.by_name["sdk.node.GetName"],{"receiver_id":material}),{"value":"Renamed material"})
            call("begin_edit_transaction")
            write("SetRelPos",[9,9,9]);call("rollback_edit_transaction")
            self.assertEqual(call("get_transform",object_id=mesh)["position"],[4,5,6])
            owner.close()

    def test_local_manifest_setter_uses_generic_independent_readback(self):
        from capability_registry.sdk_readers import reader_contracts
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.external_owner import ExternalOwner
        from unittest.mock import patch
        read_policy=[{"receiver":"object","method":"GetReviewedValue","arguments":[],
                      "result":"integer","guard":None,"review_id":"fixture-read"}]
        reader_id=next(r["id"] for r in reader_contracts(read_policy) if r["method"]=="GetReviewedValue")
        write_policy=[{"receiver":"object","method":"SetReviewedValue","reader_id":reader_id,
                       "bounds":[0,20],"review_id":"fixture-write"}]
        options={"rules":{},"native_reader_policy":read_policy,"native_writer_policy":write_policy}
        def setter(node,value):node.fields[50]=(2,value)
        with tempfile.TemporaryDirectory() as tmp, patch.object(ParameterNode,"GetReviewedValue",lambda node:node.fields[50][1],create=True),patch.object(ParameterNode,"SetReviewedValue",setter,create=True):
            root=Path(tmp);source=root/"source.c4d";doc=Doc();doc.InsertObject(ParameterNode(40,{50:(2,1)}));save(doc,source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",**options)
            obj=editor.describe()["objects"][0]["object_id"]
            owner=ExternalOwner(editor,identity);ident=editor.by_name["sdk.object.SetReviewedValue"]
            def write(value):return owner.invoke(ident,{"receiver_id":obj,"a0":value})
            def control(name):return owner.invoke(editor.by_name[name],{})
            with self.assertRaises(Rejected):write(7)
            control("begin_edit_transaction")
            with self.assertRaises(Rejected):write(21)
            self.assertEqual(write(7),{"value":7})
            control("rollback_edit_transaction")
            self.assertEqual(owner.invoke(reader_id,{"receiver_id":obj}),{"value":1})
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options=options)
            jobs=AgentJobs(cp);job=jobs.create(editor,[[{"id":"write","capability_id":ident,"arguments":{"receiver_id":obj,"a0":9}}]])
            self.assertEqual(jobs.advance(job)["status"],"completed")
            restored=cp.restore(jobs.load(job)["checkpoint"])
            self.assertEqual(restored.invoke(reader_id,{"receiver_id":obj}),{"value":9})
            owner.close()

    def test_local_manifest_adds_native_reader_without_dispatch_changes(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.external_owner import ExternalOwner
        from unittest.mock import patch
        policy=[{"receiver":"point","method":"GetReviewedCount","arguments":[],
                 "result":"count","guard":None,"review_id":"fixture-count"}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(Point,"GetReviewedCount",lambda obj:obj.GetPointCount(),create=True):
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={},native_reader_policy=policy)
            mesh=editor.describe()["objects"][1]["object_id"]
            owner=ExternalOwner(editor,identity)
            ident=editor.by_name["sdk.point.GetReviewedCount"]
            self.assertEqual(owner.invoke(ident,{"receiver_id":mesh}),{"value":4})
            with self.assertRaises(Rejected):owner.invoke(ident,{"receiver_id":mesh,"a0":1})
            options={"rules":{},"native_reader_policy":policy}
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options=options)
            jobs=AgentJobs(cp);job=jobs.create(editor,[[{"id":"count","capability_id":ident,"arguments":{"receiver_id":mesh}}]])
            self.assertEqual(jobs.advance(job)["status"],"completed")
            self.assertEqual(jobs.load(job)["results"]["count"],{"value":4})
            other=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            with self.assertRaises(ValueError):other.restore(jobs.load(job)["checkpoint"])
            with self.assertRaises(ValueError):
                ExternalEditor.open(c4d,source,root/"bad",rules={},native_reader_policy=[{**policy[0],"method":"SetName"}])
            owner.close()

    def test_generic_direct_sdk_reader_signature_contract(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            info=call("inventory");mesh=info["objects"][1]["object_id"];parent=info["objects"][0]["object_id"]
            material=info["materials"][0]["material_id"]
            methods=call("discover_sdk_methods",receiver_id=mesh)["by_name"]
            def invoke(method,*args,receiver=mesh):
                return owner.invoke(methods[method],{"receiver_id":receiver,**{"a"+str(i):v for i,v in enumerate(args)}})["value"]
            self.assertEqual(invoke("GetUp"),parent)
            self.assertEqual(invoke("GetPoint",2),[1.,1.,0.])
            self.assertEqual(invoke("GetPolygonCount"),1)
            self.assertEqual(invoke("GetAllPoints"),[[0.,0.,0.],[1.,0.,0.],[1.,1.,0.],[0.,1.,0.]])
            self.assertEqual(invoke("GetAllPolygons"),[[0,1,2,3]])
            self.assertEqual(invoke("GetName",receiver=material),"material")
            self.assertEqual(invoke("GetDown"),"")
            for arguments in ((True,),(-1,),(4,),()):
                with self.assertRaises(Rejected):invoke("GetPoint",*arguments)
            with self.assertRaises(Rejected):invoke("GetPoint",0,receiver=material)
            with self.assertRaises(Rejected):owner.invoke("SetRelPos",{"receiver_id":mesh})
            self.assertNotIn("invoke_sdk_reader",editor.by_name)
            self.assertNotIn("invoke_sdk_writer",editor.by_name)
            allowed={"effect:read","capability:"+methods["GetPoint"]}
            restricted=ExternalOwner(editor,("a"*64,"fixture","b"*64),permissions=allowed)
            self.assertEqual(restricted.invoke(methods["GetPoint"],{"receiver_id":mesh,"a0":0})["value"],[0.,0.,0.])
            with self.assertRaises(Rejected):restricted.invoke(methods["GetName"],{"receiver_id":mesh})
            restricted.close()
            owner.close()

    def test_direct_discovered_sdk_properties_and_policy_checkpoint(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.sdk_properties import compile_symbolic_rules
        c4d=api()
        for k,v in {"DTYPE_REAL":1,"DTYPE_LONG":2,"DTYPE_VECTOR":3,"DTYPE_BOOL":4,"DESCFLAGS_DESC_NONE":0,
            "DESCFLAGS_GET_NONE":0,"DESCFLAGS_SET_NONE":0,"DESC_HIDE":1,"DESC_READONLY":2,"DESC_NAME":3,
            "Oextrude":40,"EXTRUDEOBJECT_EXTRUSIONOFFSET":50}.items():setattr(c4d,k,v)
        rules,missing=compile_symbolic_rules(c4d,[
            ("extrude.offset","Oextrude","EXTRUDEOBJECT_EXTRUSIONOFFSET","Float",1,100,()),
            ("missing","Oextrude","NO_SUCH_PROPERTY","Float",0,1,())])
        self.assertEqual(missing,["missing"])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            node=ParameterNode(40,{50:(1,10.),51:(2,7),52:(3,Vec(1,2,3)),53:(99,"unsupported")})
            doc.InsertObject(node);save(doc,source)
            identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules=rules,description_read_types=(40,))
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            ident=call("inventory")["objects"][0]["object_id"]
            entries=call("inspect_description",object_id=ident)["parameters"]
            ids={e["path"][0][0]:e for e in entries}
            self.assertTrue(ids[50]["writable"]);self.assertTrue(ids[51]["readable"])
            self.assertFalse(ids[51]["writable"]);self.assertFalse(ids[53]["readable"])
            self.assertEqual(call("get_parameter",object_id=ident,parameter=ids[51]["property_id"]),{"value":7})
            self.assertEqual(call("get_parameter",object_id=ident,parameter=ids[52]["property_id"]),{"value":[1.,2.,3.]})
            with self.assertRaises(Rejected):call("get_parameter",object_id=ident,parameter=ids[53]["property_id"])
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("set_parameter",object_id=ident,parameter=ids[51]["property_id"],value=8)
            call("set_parameter",object_id=ident,parameter=ids[50]["property_id"],value=25.)
            call("set_parameter",object_id=ident,parameter="extrude.offset",value=30.)
            call("commit_edit_transaction")
            self.assertEqual(call("get_parameter",object_id=ident,parameter=ids[50]["property_id"]),{"value":30.})
            options={"rules":rules,"description_read_types":(40,)}
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options=options)
            key=cp.save(editor)
            changed=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":rules})
            with self.assertRaisesRegex(ValueError,"property policy mismatch"):changed.restore(key)
            restored=cp.restore(key)
            self.assertEqual(restored.invoke(restored.by_name["get_parameter"],{"object_id":ident,"parameter":ids[51]["property_id"]}),{"value":7})
            jobs=AgentJobs(cp)
            def step(ident,operation,**args):return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
            job=jobs.create(editor,[[step("discover","discover_parameters",object_id=ident)],
                [step("write","set_parameter",object_id=ident,parameter={"$result":["discover","by_name","extrude.offset"]},value=40.)]])
            jobs.advance(job);self.assertEqual(jobs.advance(job)["status"],"completed")
            self.assertEqual(jobs.load(job)["results"]["write"],{"value":40.})
            owner.close()

    def test_parameter_value_preserves_integer_and_boolean(self):
        self.assertIs(type(validate_value(12,VALUE)),int)
        self.assertIs(type(validate_value(True,VALUE)),bool)
        with self.assertRaises(Rejected):validate_value(float("nan"),VALUE)

    def test_blank_creation_benchmark_through_jobs(self):
        from host.cinema4d.agent_jobs import verify_agent_jobs
        with tempfile.TemporaryDirectory() as tmp:
            c4d=api()
            def blank():
                doc=Doc();doc.root=None;doc.materials=[];return doc
            c4d.documents.BaseDocument=blank
            c4d.Onull=1;c4d.Ocube=3;c4d.Ocamera=10;c4d.Olight=11
            c4d.BaseObject=lambda kind:Mesh() if kind==3 else Node(kind,"")
            c4d.BaseTime=lambda frame,fps:(frame,fps)
            c4d.BUILDFLAGS_NONE=0
            result=verify_agent_jobs(c4d,tmp,("a"*64,"fixture","b"*64),editor_options={"rules":{}})
            self.assertEqual(result,{"verified":True,"stages":3,"objects":5,"evaluated_geometry":True,"resumed":True,
                "editable_mesh":True,"material_assignment":True,"direct_sdk_signatures_verified":True})

    def test_evaluated_geometry_and_paginated_scene_search(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api()
            c4d.BaseTime=lambda frame,fps:(frame,fps)
            c4d.BUILDFLAGS_NONE=0
            Node.GetCache=lambda self:None
            Node.GetDeformCache=lambda self:None
            Doc.GetClone=lambda self,flags:copy.deepcopy(self)
            Doc.SetTime=lambda self,time:None
            Doc.ExecutePasses=lambda self,*args:True
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            call=lambda name,**args:owner.invoke(editor.by_name[name],args)
            page=call("search_scene",query="mesh",offset=0,limit=1)
            self.assertEqual(page["total"],1)
            mesh=page["objects"][0]["object_id"]
            result=call("evaluate_geometry",object_id=mesh,frame=15)
            self.assertEqual((result["points"],result["polygons"]),(4,1))
            self.assertEqual(result["geometry"][0]["local_bounds"],{"minimum":[0,0,0],"maximum":[1,1,0]})
            self.assertFalse(result["simulation_replay_verified"])
            owner.close()

    def test_multiframe_observation_is_bounded_and_independent(self):
        from unittest.mock import patch
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        from host.cinema4d.observation import sample_evaluated_geometry
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();c4d.BaseTime=lambda frame,fps:(frame,fps);c4d.BUILDFLAGS_NONE=0
            identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            mesh=editor.describe()["objects"][1]["object_id"]
            owner=ExternalOwner(editor,identity)
            def passes(doc,*args):
                frame=doc.time[0]
                doc.root.child.points[0].x=frame
                doc.root.child.pos.x=frame
                return True
            with patch.object(Doc,"SetTime",lambda doc,time:setattr(doc,"time",time)),patch.object(Doc,"ExecutePasses",passes):
                def sample(frames):
                    return owner.invoke(editor.by_name["sample_evaluated_geometry"],{"object_id":mesh,"frames":frames})
                data=sample([0,5,10])
                self.assertEqual(data["total_points"],12)
                self.assertEqual(data["total_polygons"],3)
                self.assertEqual([s["frame"] for s in data["samples"]],[0,5,10])
                self.assertEqual([s["source_global_matrix"][0] for s in data["samples"]],[0,5,10])
                self.assertEqual(len({s["geometry_sha256"] for s in data["samples"]}),3)
                self.assertFalse(data["simulation_replay_verified"])
                self.assertEqual(data["evaluation_mode"],"independent_document_clones")
                self.assertEqual(sample([0,5,10]),data)
                self.assertEqual(editor.doc.root.child.points[0].x,0)
                self.assertEqual(editor.doc.root.child.pos.x,0)
                for frames in ([5,5],[5,0],[],list(range(9))):
                    with self.assertRaises(Rejected):sample(frames)
                with patch("host.cinema4d.observation.MAX_SAMPLE_POINTS",7):
                    with self.assertRaises(Rejected):sample_evaluated_geometry(editor,mesh,[0,1])
            checkpoints=ExternalCheckpoints(c4d,root/"jobs",identity,policy_revision="fixture",editor_options={"rules":{}})
            jobs=AgentJobs(checkpoints)
            read={"id":"read","capability_id":editor.by_name["sample_evaluated_geometry"],"arguments":{"object_id":mesh,"frames":[0,1]}}
            write={"id":"write","capability_id":editor.by_name["sdk.object.SetName"],"arguments":{"receiver_id":mesh,"a0":"edited"}}
            with self.assertRaises(ValueError):jobs.create(editor,[[read,write]])
            owner.close()

    def test_durable_jobs_resume_and_explicit_recovery(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs,atomic_json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            checkpoints=ExternalCheckpoints(c4d,root/"jobs",identity,policy_revision="fixture",editor_options={"rules":{}})
            jobs=AgentJobs(checkpoints)
            obj=editor.describe()["objects"][0]["object_id"]
            call=lambda ident,operation,**args:{"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
            plan=[[call("first","sdk.object.SetName",receiver_id=obj,a0="stage one")],
                  [call("second","sdk.object.SetName",receiver_id=obj,a0={"$result":["first","name"]})],
                  [call("observed","search_scene",query="stage one",offset=0,limit=1)]]
            with self.assertRaises(ValueError):
                jobs.create(editor,[[call("bad","sdk.object.SetName",receiver_id=obj,a0={"$result":["later","name"]})]])
            job=jobs.create(editor,plan)
            self.assertEqual(jobs.advance(job)["status"],"ready")
            # Simulated process restart and an interrupted stage marker.
            restarted=AgentJobs(checkpoints);data=restarted.load(job)
            data["status"]="running";atomic_json(restarted.path(job),data)
            with self.assertRaises(ValueError):restarted.advance(job)
            restarted.recover(job)
            self.assertEqual(restarted.advance(job)["status"],"ready")
            self.assertEqual(restarted.advance(job)["status"],"completed")
            self.assertEqual(restarted.load(job)["results"]["observed"]["total"],1)
            saved=checkpoints.restore(restarted.load(job)["checkpoint"],source_path=source)
            self.assertEqual(saved.describe()["objects"][0]["object_id"],obj)
            self.assertEqual(saved.describe()["objects"][0]["name"],"stage one")
            self.assertEqual(load(source).root.GetName(),"unknown plugin")

    def test_job_source_provenance_survives_restart(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs,atomic_json,read_json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            checkpoints=ExternalCheckpoints(c4d,root/"jobs",identity,policy_revision="fixture",editor_options={"rules":{}})
            jobs=AgentJobs(checkpoints)
            obj=editor.describe()["objects"][0]["object_id"]
            call={"id":"edit","capability_id":editor.by_name["sdk.object.SetName"],"arguments":{"receiver_id":obj,"a0":"edited"}}
            job=jobs.create(editor,[[call]])
            key=jobs.load(job)["checkpoint"]
            self.assertEqual(checkpoints.restore(key).source_path,source.resolve())
            other=root/"copy.c4d";other.write_bytes(source.read_bytes())
            with self.assertRaisesRegex(ValueError,"path mismatch"):
                checkpoints.restore(key,source_path=other)
            # Legacy source-backed manifests need an explicit trusted path.
            manifest=checkpoints.root/(key+".json")
            data=read_json(manifest);legacy=dict(data);legacy["schema"]=1;legacy.pop("source_path")
            atomic_json(manifest,legacy)
            with self.assertRaisesRegex(ValueError,"legacy checkpoint"):
                checkpoints.restore(key)
            self.assertEqual(checkpoints.restore(key,source_path=source).source_path,source.resolve())
            atomic_json(manifest,data)
            source.write_bytes(b"changed")
            restarted=AgentJobs(checkpoints)
            with self.assertRaisesRegex(ValueError,"original source changed"):
                restarted.advance(job)
            self.assertEqual(restarted.load(job)["cursor"],0)
            self.assertEqual(restarted.load(job)["status"],"ready")
            self.assertEqual(source.read_bytes(),b"changed")

    def test_job_static_validation_precedes_checkpoint(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            checkpoints=ExternalCheckpoints(editor.c4d,root/"jobs",("a"*64,"fixture","b"*64),
                policy_revision="fixture",editor_options={"rules":{}})
            jobs=AgentJobs(checkpoints)
            obj=editor.describe()["objects"][0]["object_id"]
            def call(ident,operation,**args):
                return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
            first=call("first","get_transform",object_id=obj)
            for args in (
                {"receiver_id":obj},
                {"receiver_id":obj,"a0":False},
                {"receiver_id":obj,"a0":"valid","extra":0},
                {"receiver_id":obj,"a0":{"$result":["first","position",-1]}},
                {"receiver_id":obj,"a0":{"$result":["first","position"],"extra":0}},
            ):
                with self.assertRaises(ValueError):
                    jobs.create(editor,[[first,call("bad","sdk.object.SetName",**args)]])
            bad=call("bad","set_transform",object_id=obj,position=[{"$result":["first","position",0]},False,0],
                rotation=[0,0,0],scale=[1,1,1])
            with self.assertRaises(ValueError):jobs.create(editor,[[first,bad]])
            self.assertEqual(list(checkpoints.root.glob("*.c4d")),[])
            self.assertEqual(list(jobs.root.glob("*.json")),[])
            valid=call("valid","set_transform",object_id=obj,position=[{"$result":["first","position",0]},3,0],
                rotation=[0,0,0],scale=[1,1,1])
            job=jobs.create(editor,[[first],[valid]])
            self.assertEqual(jobs.advance(job)["status"],"ready")
            self.assertEqual(jobs.advance(job)["status"],"completed")

    def test_bitmap_creation_rollback_and_asset_integrity(self):
        import hashlib
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            asset=root/"texture.png";asset.write_bytes(b"fixture image")
            second=root/"other.png";second.write_bytes(b"other image")
            assets={"texture":asset,"other":second};identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(api(),source,root/"output",rules={},assets=assets)
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            mat=call("inventory")["materials"][0]["material_id"]
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("attach_color_bitmap",material_id=mat,asset="missing")
            expected={"asset":"texture","sha256":hashlib.sha256(b"fixture image").hexdigest(),"enabled":True}
            self.assertEqual(call("attach_color_bitmap",material_id=mat,asset="texture"),expected)
            with self.assertRaises(Rejected):call("attach_color_bitmap",material_id=mat,asset="other")
            call("rollback_edit_transaction")
            self.assertEqual(call("get_color_bitmap",material_id=mat)["asset"],"")
            call("begin_edit_transaction")
            call("attach_color_bitmap",material_id=mat,asset="texture")
            call("set_bitmap_asset",material_id=mat,shader=1,asset="other")
            call("commit_edit_transaction")
            cp=ExternalCheckpoints(editor.c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{},"assets":assets})
            key=cp.save(editor);restored=cp.restore(key)
            self.assertEqual(restored.invoke(restored.by_name["get_color_bitmap"],{"material_id":mat})["asset"],"other")
            second.write_bytes(b"changed")
            with self.assertRaises(Rejected):call("get_color_bitmap",material_id=mat)
            self.assertIsNone(load(source).materials[0].GetFirstShader())
            owner.close()

    def test_mograph_job_rules_and_native_data_observation_contract(self):
        from host.cinema4d.agent_jobs import verify_mograph_jobs
        from host.cinema4d.external_editor import creative_parameter_rules
        c4d=api()
        constants={"Omgcloner":40,"Ocube":3,"ID_MG_MOTIONGENERATOR_MODE":50,"ID_MG_MOTIONGENERATOR_MODE_LINEAR":1,
            "MG_LINEAR_MODE":51,"MG_LINEAR_MODE_STEP":1,"MG_LINEAR_COUNT":52,"MG_LINEAR_OBJECT_POSITION":53,
            "DTYPE_REAL":1,"DTYPE_LONG":2,"DTYPE_VECTOR":3,"DESCFLAGS_DESC_NONE":0,"DESCFLAGS_GET_NONE":0,
            "DESCFLAGS_SET_NONE":0,"DESC_HIDE":1,"DESC_READONLY":2,"BUILDFLAGS_NONE":0,"MODATA_MATRIX":1}
        for key,value in constants.items():setattr(c4d,key,value)
        c4d.BaseTime=lambda frame,fps:(frame,fps)
        def blank():
            doc=Doc();doc.root=None;doc.materials=[];return doc
        c4d.documents.BaseDocument=blank
        c4d.BaseObject=lambda kind:ParameterNode(kind,{50:(2,0),51:(2,0),52:(2,3),53:(3,Vec(0,50,0))}) if kind==40 else Mesh()
        def fake_modata(node):
            # Synthetic data tests the API path, not Maxon MoGraph itself.
            count=node.fields[52][1];step=node.fields[53][1]
            matrices=[SimpleNamespace(off=Vec(i*step.x,i*step.y,i*step.z),v1=Vec(1,0,0),v2=Vec(0,1,0),v3=Vec(0,0,1))
                      for i in range(count)]
            return SimpleNamespace(GetCount=lambda:count,GetArray=lambda kind:matrices)
        c4d.modules=SimpleNamespace(mograph=SimpleNamespace(GeGetMoData=fake_modata))
        rules=creative_parameter_rules(c4d)
        with tempfile.TemporaryDirectory() as tmp:
            result=verify_mograph_jobs(c4d,tmp,("a"*64,"fixture","b"*64),editor_options={"rules":rules})
            self.assertEqual(result,{"verified":True,"initial_clones":4,"revised_clones":6,"editable_source":True,"resumed":True})

    def test_joint_pose_sampling_preserves_scoped_hierarchy(self):
        from unittest.mock import patch
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.agent_jobs import primitive_factories
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);c4d=api();c4d.Ojoint=40
            c4d.BaseObject=lambda kind:Node(kind,"")
            c4d.BaseTime=lambda frame,fps:(frame,fps);c4d.BUILDFLAGS_NONE=0
            def blank():
                doc=Doc();doc.root=None;doc.materials=[];return doc
            c4d.documents.BaseDocument=blank
            editor=ExternalEditor.new(c4d,root,rules={},resource_rules=primitive_factories(c4d))
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            call("begin_edit_transaction")
            joint=call("create_reviewed_object",factory="joint",parent_id="",name="Root")["object_id"]
            tip=call("create_reviewed_object",factory="joint",parent_id=joint,name="Tip")["object_id"]
            call("commit_edit_transaction")
            def passes(doc,*args):
                doc.root.child.pos.x=doc.time[0];return True
            with patch.object(Doc,"SetTime",lambda doc,time:setattr(doc,"time",time)),patch.object(Doc,"ExecutePasses",passes):
                result=call("sample_joint_pose",object_id=joint,frames=[0,10,20])
                self.assertEqual(result["joint_count"],2)
                self.assertEqual([s["joints"][1]["global_matrix"][0] for s in result["samples"]],[0,10,20])
                self.assertTrue(all(s["joints"][1]["parent_id"]==joint and s["joints"][1]["object_id"]==tip for s in result["samples"]))
                self.assertFalse(result["skin_deformation_verified"])
                self.assertEqual(editor.doc.root.child.pos.x,0)
                with self.assertRaises(Rejected):call("sample_joint_pose",object_id=joint,frames=[1,1])
            owner.close()

    def test_resource_relationship_pagination_and_stable_handles(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            tag=Texture();tag.SetMaterial(doc.materials[0]);tag.restriction="selection";doc.root.child.InsertTag(tag)
            save(doc,source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            info=call("inventory");mesh=info["objects"][1]["object_id"];parent=info["objects"][0]["object_id"]
            material=info["materials"][0]["material_id"]
            first=call("inspect_resource_relationships",object_id="",offset=0,limit=1)
            self.assertEqual(first["total"],2)
            self.assertEqual(first["relationships"],[{"source":mesh,"kind":"parent","target":parent,"resolved":True}])
            second=call("inspect_resource_relationships",object_id=mesh,offset=first["next_offset"],limit=1)
            self.assertEqual(second["relationships"],[{"source":mesh,"kind":"texture_material","target":material,
                "resolved":True,"tag_ordinal":0,"restriction":"selection"}])
            self.assertIsNone(second["next_offset"]);self.assertFalse(second["complete_dependency_graph"])
            with self.assertRaises(Rejected):call("inspect_resource_relationships",object_id="foreign:1",offset=0,limit=1)
            owner.close()

    def test_job_and_checkpoint_budgets_fail_without_publication(self):
        from unittest.mock import patch
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="fixture",editor_options={"rules":{}})
            with patch("host.cinema4d.agent_jobs.MAX_CHECKPOINT_BYTES",1):
                with self.assertRaisesRegex(ValueError,"checkpoint storage quota"):cp.save(editor)
            self.assertEqual(cp.usage(),(0,0))
            jobs=AgentJobs(cp)
            mesh=editor.describe()["objects"][1]["object_id"]
            job=jobs.create(editor,[[{"id":"read","capability_id":editor.by_name["get_mesh"],"arguments":{"object_id":mesh}}]])
            old=jobs.load(job)["checkpoint"];usage=cp.usage()
            with patch("host.cinema4d.agent_jobs.MAX_CHECKPOINT_COUNT",1):
                with self.assertRaisesRegex(ValueError,"checkpoint storage quota"):cp.save(editor)
            with patch("host.cinema4d.agent_jobs.MAX_JOB_RESULTS",8):
                with self.assertRaisesRegex(ValueError,"job result budget"):jobs.advance(job)
            state=jobs.load(job)
            self.assertEqual((state["status"],state["cursor"],state["checkpoint"],state["results"]),("interrupted",0,old,{}))
            self.assertEqual(cp.usage(),usage)
            jobs.recover(job);self.assertEqual(jobs.advance(job)["status"],"completed")

    def test_procedural_job_parameter_rules_and_generated_observation(self):
        from unittest.mock import patch
        from host.cinema4d.agent_jobs import verify_procedural_jobs
        from host.cinema4d.external_editor import creative_parameter_rules
        c4d=api()
        constants={"Oextrude":40,"Olight":41,"EXTRUDEOBJECT_EXTRUSIONOFFSET":50,"EXTRUDEOBJECT_DIRECTION":51,
            "EXTRUDEOBJECT_DIRECTION_X":1,"EXTRUDEOBJECT_DIRECTION_Y":2,"EXTRUDEOBJECT_DIRECTION_Z":3,
            "LIGHT_COLOR":52,"LIGHT_BRIGHTNESS":53,"LIGHT_TYPE":54,
            "LIGHT_TYPE_OMNI":0,"LIGHT_TYPE_SPOT":1,"LIGHT_TYPE_AREA":2,"LIGHT_TYPE_DISTANT":3,
            "DTYPE_REAL":1,"DTYPE_LONG":2,"DTYPE_VECTOR":3,"DESCFLAGS_DESC_NONE":0,"DESCFLAGS_GET_NONE":0,
            "DESCFLAGS_SET_NONE":0,"DESC_HIDE":1,"DESC_READONLY":2,"BUILDFLAGS_NONE":0}
        for key,value in constants.items():setattr(c4d,key,value)
        c4d.BaseTime=lambda frame,fps:(frame,fps)
        def blank():
            doc=Doc();doc.root=None;doc.materials=[];return doc
        c4d.documents.BaseDocument=blank
        c4d.BaseObject=lambda kind:ParameterNode(kind,{50:(1,20.),51:(2,0)} if kind==40 else
            {52:(3,Vec(1,1,1)),53:(1,1.),54:(2,0)})
        rules=creative_parameter_rules(c4d)
        self.assertEqual(rules["extrude.direction"]["choices"]["EXTRUDEOBJECT_DIRECTION_Z"],3)
        with tempfile.TemporaryDirectory() as tmp:
            probe=ExternalEditor.new(c4d,tmp,rules=rules)
            with self.assertRaises(Rejected):probe._param_value(rules["extrude.direction"],99,write=True)
            # This is deliberately a synthetic cache; only licensed SDK
            # acceptance can establish native extrusion behavior.
            def passes(doc,*args):
                node=doc.root
                while node is not None:
                    if node.GetType()==40:
                        node.cache=Mesh()
                        node.cache.points[2].z=node.fields[50][1]
                    node=node.GetNext()
                return True
            with patch.object(Doc,"ExecutePasses",passes):
                result=verify_procedural_jobs(c4d,tmp,("a"*64,"fixture","b"*64),editor_options={"rules":rules})
            self.assertEqual(result,{"verified":True,"stages":4,"editable_profile":True,"generated_geometry":True,
                "parameter_revision":True,"light_settings":True,"resumed":True})

    def test_linear_spline_creation_closure_and_restore(self):
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            args={"name":"Profile","parent_id":"","points":[[0,0,0],[5,0,0],[5,5,0]],"closed":True}
            with self.assertRaises(Rejected):call("create_linear_spline",**args)
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("create_linear_spline",**{**args,"points":[[0,0,0],[1,0,0]]})
            with self.assertRaises(Rejected):call("create_linear_spline",**{**args,"points":[[0,0,0],[0,0,0],[1,0,0]]})
            ident=call("create_linear_spline",**args)["object_id"]
            self.assertEqual(call("get_linear_spline",object_id=ident),{"points":args["points"],"closed":True})
            call("set_linear_spline_closed",object_id=ident,closed=False)
            call("sdk.point.SetPoint",receiver_id=ident,a0=2,a1=[5,6,0])
            call("commit_edit_transaction")
            expected={"points":[[0,0,0],[5,0,0],[5,6,0]],"closed":False}
            cp=ExternalCheckpoints(c4d,root/"checkpoints",identity,policy_revision="fixture",editor_options={"rules":{}})
            restored=cp.restore(cp.save(editor))
            self.assertEqual(restored.invoke(restored.by_name["get_linear_spline"],{"object_id":ident}),expected)
            call("begin_edit_transaction")
            call("set_linear_spline_closed",object_id=ident,closed=True)
            call("rollback_edit_transaction")
            self.assertEqual(call("get_linear_spline",object_id=ident),expected)
            owner.close()

    def test_create_polygon_mesh_validation_and_rollback(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            parent=call("inventory")["objects"][0]["object_id"]
            args={"name":"Panel","parent_id":parent,"points":[[0,0,0],[1,0,0],[0,1,0]],"polygons":[[0,1,2]]}
            with self.assertRaises(Rejected):call("create_polygon_mesh",**args)
            call("begin_edit_transaction")
            for face in ([0,0,2],[0,1,3]):
                with self.assertRaises(Rejected):call("create_polygon_mesh",**{**args,"polygons":[face]})
            first=call("create_polygon_mesh",**args)["object_id"]
            self.assertEqual(call("get_mesh",object_id=first),{"points":args["points"],"polygons":args["polygons"]})
            call("rollback_edit_transaction")
            with self.assertRaises(Rejected):call("get_mesh",object_id=first)
            call("begin_edit_transaction")
            second=call("create_polygon_mesh",**args)["object_id"]
            self.assertNotEqual(first,second)
            call("commit_edit_transaction")
            self.assertTrue(call("save_scene")["verified"])
            owner.close()

    def test_material_creation_assignment_rollback_and_checkpoint(self):
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            info=call("inventory");mesh=info["objects"][1]["object_id"];old=info["materials"][0]["material_id"]
            with self.assertRaises(Rejected):call("create_standard_material",name="outside",color=[0,0,0])
            call("begin_edit_transaction")
            first=call("create_standard_material",name="First",color=[.2,.3,.4])["material_id"]
            call("assign_standard_material",object_id=mesh,material_id=first)
            self.assertEqual(call("get_material_assignment",object_id=mesh),{"material_id":first})
            call("set_material_color",material_id=first,value=[.4,.5,.6])
            with self.assertRaises(Rejected):call("assign_standard_material",object_id=mesh,material_id=old)
            call("rollback_edit_transaction")
            self.assertEqual(call("get_material_assignment",object_id=mesh),{"material_id":""})
            self.assertEqual(call("inventory")["materials"],info["materials"])
            with self.assertRaises(Rejected):call("get_material_color",material_id=first)
            call("begin_edit_transaction")
            second=call("create_standard_material",name="Second",color=[.6,.5,.4])["material_id"]
            self.assertNotEqual(first,second)
            call("assign_standard_material",object_id=mesh,material_id=second)
            call("commit_edit_transaction")
            cp=ExternalCheckpoints(c4d,root/"checkpoints",identity,policy_revision="fixture",editor_options={"rules":{}})
            saved=cp.restore(cp.save(editor))
            self.assertEqual(saved.invoke(saved.by_name["get_material_assignment"],{"object_id":mesh}),{"material_id":second})
            self.assertEqual(saved.invoke(saved.by_name["get_material_color"],{"material_id":second}),{"value":[.6,.5,.4]})
            self.assertEqual(saved.describe()["materials"][0]["material_id"],old)
            self.assertEqual(len(load(source).materials),1)
            self.assertEqual(load(source).root.child.GetTags(),[])
            owner.close()

    def test_external_owner_dispatch_and_permission_boundary(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source.c4d"; save(Doc(),source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            identity=("a"*64,"fixture","b"*64)
            denied=ExternalOwner(editor,identity,permissions=[])
            with self.assertRaises(Rejected):denied.invoke(editor.by_name["inventory"],{})
            denied.close()
            owner=ExternalOwner(editor,identity)
            call=lambda operation,**args:owner.invoke(editor.by_name[operation],args)
            obj=call("inventory")["objects"][0]["object_id"]
            with self.assertRaises(Rejected):call("sdk.object.SetName",receiver_id=obj,a0="outside")
            call("begin_edit_transaction")
            call("sdk.object.SetName",receiver_id=obj,a0="inside")
            call("rollback_edit_transaction")
            self.assertEqual(call("inventory")["objects"][0]["name"],"unknown plugin")
            owner.close()

    def test_reviewed_subtree_contract_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.c4d";save(Doc(),path)
            c4d=api()
            c4d.AliasTrans=lambda:SimpleNamespace(Init=lambda doc:True,Translate=lambda flag:None)
            policy={"preflight":lambda doc,branch,op:len(branch),
                    "verify":lambda doc,before,branch,copies,op: before==len(branch) and (len(copies)==before if op=="duplicate_subtree" else not copies)}
            editor=ExternalEditor.open(c4d,path,Path(tmp)/"output",rules={},resource_rules={"subtree":policy})
            call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
            root,mesh,animated=[r["object_id"] for r in call("inventory")["objects"]]
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("delete_subtree",object_id=root,expected_count=1)
            clone=call("duplicate_subtree",object_id=root,name="copy")
            self.assertEqual(len(clone["object_ids"]),2)
            self.assertEqual(call("delete_subtree",object_id=clone["object_id"],expected_count=2),{"deleted_count":2})
            call("delete_subtree",object_id=root,expected_count=2)
            self.assertEqual([r["object_id"] for r in call("inventory")["objects"]],[animated])
            call("rollback_edit_transaction")
            self.assertEqual([r["object_id"] for r in call("inventory")["objects"]],[root,mesh,animated])
    def test_reviewed_factory_rejects_unregistered_type_and_restores_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source.c4d";save(Doc(),source)
            c4d=api()
            c4d.BaseObject=lambda kind:Node(kind,"")
            editor=ExternalEditor.open(c4d,source,root/"output",rules={},
                resource_rules={"reviewed":{"type":42,"verify":lambda doc,obj:obj.GetType()==42}})
            call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):
                call("create_reviewed_object",factory="42",parent_id="",name="unreviewed")
            first=call("create_reviewed_object",factory="reviewed",parent_id="",name="reviewed")["object_id"]
            self.assertEqual(call("inventory")["objects"][0]["type"],42)
            call("rollback_edit_transaction")
            with self.assertRaises(Rejected):call("get_transform",object_id=first)
            call("begin_edit_transaction")
            second=call("create_reviewed_object",factory="reviewed",parent_id="",name="reviewed")["object_id"]
            self.assertNotEqual(first,second)
            call("commit_edit_transaction")
            self.assertTrue(call("save_scene")["verified"])

    def test_package_isolation_rejects_external_and_unresolved_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source.c4d";save(Doc(),source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            editor.c4d.GETALLASSETSRESULT_OK=1
            package=root/"package";package.mkdir(); local=package/"texture.png";local.write_bytes(b"image")
            editor._asset_rows=lambda doc:(1,[{"filename":str(local),"exists":True}])
            self.assertEqual(editor._isolated_assets(editor.doc,package),1)
            for bad in ("texture.png","asset:///example",str(source)):
                editor._asset_rows=lambda doc,bad=bad:(1,[{"filename":bad,"exists":True}])
                with self.assertRaises(RuntimeError):editor._isolated_assets(editor.doc,package)

    def test_structural_identity_resize_and_render_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.c4d";save(Doc(),path)
            editor=ExternalEditor.open(api(),path,Path(tmp)/"output",rules={})
            call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
            root,mesh,animated=[r["object_id"] for r in call("inventory")["objects"]]
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("reparent_object",object_id=root,parent_id=mesh)
            call("reparent_object",object_id=mesh,parent_id="")
            self.assertEqual(call("inventory")["objects"][0]["object_id"],mesh)
            clone=call("duplicate_object",object_id=mesh,name="clone")["object_id"]
            self.assertNotEqual(clone,mesh)
            call("delete_object",object_id=clone)
            with self.assertRaises(Rejected):call("get_transform",object_id=clone)
            self.assertEqual(call("triangulate_mesh",object_id=mesh)["polygons"],[[0,1,2],[0,2,3]])
            call("replace_mesh",object_id=mesh,points=[[0,0,0],[1,0,0],[0,1,0]],polygons=[[0,1,2]])
            self.assertEqual(call("get_geometry",object_id=mesh),{"points":3,"polygons":1})
            self.assertEqual(call("get_ngons",object_id=mesh)["polygon_groups"],[0])
            call("set_render_size",width=640,height=480)
            call("rollback_edit_transaction")
            self.assertEqual(call("get_geometry",object_id=mesh),{"points":4,"polygons":1})
            self.assertEqual(call("get_render_settings")["width"],1920)
            self.assertEqual([r["object_id"] for r in call("inventory")["objects"]],[root,mesh,animated])
            call("begin_edit_transaction")
            second=call("duplicate_object",object_id=mesh,name="second")["object_id"]
            self.assertNotEqual(second,clone)
            call("commit_edit_transaction")
            self.assertTrue(call("save_scene")["verified"])

    def test_preserving_complex_file_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.c4d";save(Doc(),path);original=path.read_bytes()
            editor=ExternalEditor.open(api(),path,Path(tmp)/"output",rules={})
            call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
            info=call("inventory")
            self.assertEqual(info["fps"],30)
            unknown,mesh,animated=[r["object_id"] for r in info["objects"]]
            material=info["materials"][0]["material_id"]
            self.assertEqual(info["objects"][0]["name"],"unknown plugin")
            with self.assertRaises(Rejected):call("sdk.object.SetName",receiver_id=unknown,a0="new")
            call("begin_edit_transaction")
            call("set_transform",object_id=unknown,position=[1.25,2.5,3.75],rotation=[0,0,0],scale=[1,1,1])
            call("sdk.object.SetName",receiver_id=mesh,a0="renamed")
            call("sdk.point.SetPoint",receiver_id=mesh,a0=0,a1=[.125,.25,.5])
            with self.assertRaises(Rejected):call("sdk.polygon.SetPolygon",receiver_id=mesh,a0=0,a1=[0,1,1])
            with self.assertRaises(Rejected):call("sdk.polygon.SetPolygon",receiver_id=mesh,a0=0,a1=[0,1,999])
            call("sdk.polygon.SetPolygon",receiver_id=mesh,a0=0,a1=[0,2,1,3])
            self.assertEqual(call("sdk.polygon.GetPolygon",receiver_id=mesh,a0=0)["value"],[0,2,1,3])
            call("set_material_color",material_id=material,value=[.4,.5,.6])
            with self.assertRaises(Rejected):call("set_transform",object_id=animated,position=[1,2,3],rotation=[0,0,0],scale=[1,1,1])
            with self.assertRaises(Rejected):call("get_transform",object_id="other:1")
            call("rollback_edit_transaction")
            self.assertEqual(call("sdk.point.GetPoint",receiver_id=mesh,a0=0)["value"],[0,0,0])
            self.assertEqual(call("sdk.polygon.GetPolygon",receiver_id=mesh,a0=0)["value"],[0,1,2,3])
            self.assertEqual(call("get_material_color",material_id=material)["value"],[.1,.2,.3])
            self.assertEqual(call("inventory")["objects"][1]["name"],"original mesh")
            call("begin_edit_transaction")
            call("sdk.point.SetPoint",receiver_id=mesh,a0=0,a1=[.125,.25,.5])
            call("commit_edit_transaction")
            receipt=call("save_scene")
            self.assertTrue(receipt["verified"])
            self.assertEqual(path.read_bytes(),original)
            loaded=load(Path(tmp)/"output"/(receipt["checkpoint_id"]+".c4d"))
            self.assertEqual(loaded.root.GetName(),"unknown plugin")
            self.assertEqual(loaded.root.next.GetCTracks(),[1])
            self.assertEqual(loaded.GetFps(),30)
            self.assertEqual(loaded.root.child.GetPoint(0).x,.125)

    def test_nested_sdk_resource_leases_revoke_on_write(self):
        from host.cinema4d.external_owner import ExternalOwner
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";doc=Doc()
            doc.root.child.InsertTag(Texture())
            doc.materials[0].InsertShader(Shader(60))
            save(doc,source)
            editor=ExternalEditor.open(api(),source,root/"output",rules={})
            owner=ExternalOwner(editor,("a"*64,"fixture","b"*64))
            def call(name,**args):return owner.invoke(editor.by_name[name],args)
            info=call("inventory");mesh=info["objects"][1]["object_id"];material=info["materials"][0]["material_id"]
            def leases(ident):return call("discover_native_resources",owner_id=ident,offset=0,limit=32)["resources"]
            tag=leases(mesh)[0];shader=leases(material)[0]
            self.assertEqual(tag["family"],"tag");self.assertEqual(shader["family"],"shader")
            self.assertEqual(leases(mesh)[0]["resource_id"],tag["resource_id"])
            self.assertEqual(call("sdk.node.GetName",receiver_id=shader["resource_id"])["value"],"bitmap")
            self.assertEqual(call("sdk.node.GetType",receiver_id=tag["resource_id"])["value"],20)
            methods=call("discover_sdk_methods",receiver_id=tag["resource_id"])["methods"]
            self.assertTrue(methods and all(row["effect"]=="read" for row in methods))
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("sdk.node.GetName",receiver_id=shader["resource_id"])
            fresh=leases(material)[0]["resource_id"]
            self.assertNotEqual(fresh,shader["resource_id"])
            call("rollback_edit_transaction")
            with self.assertRaises(Rejected):call("sdk.node.GetName",receiver_id=fresh)
            self.assertNotEqual(leases(material)[0]["resource_id"],fresh)
            owner.close()

    def test_sequential_evaluation_reuses_clone_and_compares_replays(self):
        from unittest.mock import patch
        from host.cinema4d.observation import sample_sequential_geometry
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api();c4d.BaseTime=lambda frame,fps:(frame,fps);c4d.BUILDFLAGS_NONE=0
            editor=ExternalEditor.open(c4d,source,root/"output",rules={})
            ident=editor.describe()["objects"][1]["object_id"]
            clones=[]
            def clone(doc,*args):
                result=copy.deepcopy(doc);clones.append(result);return result
            def passes(doc,*args):
                doc.root.child.points[0].x+=1
                return True
            with patch.object(Doc,"GetClone",clone),patch.object(Doc,"SetTime",lambda doc,time:setattr(doc,"time",time)),patch.object(Doc,"ExecutePasses",passes):
                result=sample_sequential_geometry(editor,ident,0,3)
                self.assertEqual(len(clones),2)
                self.assertTrue(result["observed_replay_matches"])
                self.assertEqual(len({r["geometry_sha256"] for r in result["samples"]}),4)
                self.assertFalse(result["simulation_solver_verified"])
                self.assertEqual(editor.locate(ident).points[0].x,0)
                with self.assertRaises(Rejected):sample_sequential_geometry(editor,ident,0,16)
                warm=editor.invoke(editor.by_name["sample_sequential_geometry_warmup"],
                    {"object_id":ident,"warmup_first":-2,"first":0,"last":1})
                self.assertEqual(warm["warmup_frames"],2)
                self.assertEqual(warm["warmup_mismatched_frames"],[])
                self.assertEqual([s["frame"] for s in warm["samples"]],[0,1])
                self.assertEqual(warm["samples"][1]["geometry_sha256"],result["samples"][3]["geometry_sha256"])
                self.assertTrue(warm["observed_replay_matches"])
                self.assertEqual(editor.locate(ident).points[0].x,0)
                with self.assertRaises(Rejected):sample_sequential_geometry(editor,ident,0,1,warmup_first=-17)
                with self.assertRaises(Rejected):sample_sequential_geometry(editor,ident,0,1,warmup_first=1)
                def mismatch(doc,*args):
                    doc.root.child.points[0].x+=1 if doc is clones[-2] else 2
                    return True
                # One deterministic but different initial state per clone.
                def different_clone(doc,*args):
                    result=clone(doc,*args)
                    result.root.child.points[0].x=len(clones)
                    return result
                with patch.object(Doc,"GetClone",different_clone):
                    second=sample_sequential_geometry(editor,ident,0,1)
                    self.assertEqual(second["mismatched_frames"],[0,1])
                    self.assertFalse(second["observed_replay_matches"])

    def test_generic_attached_factory_verifies_checkpoint_and_rollback(self):
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.agent_jobs import ExternalCheckpoints
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.c4d";save(Doc(),source)
            c4d=api()
            # Synthetic locally reviewed tag and shader allocators. The
            # fixture does not assert that these plugins exist in Cinema 4D.
            c4d.BaseTag=lambda kind:Node(kind,"")
            def shader_initialize(node,values):node.path=values[0]
            def shader_observe(doc,owner,node):return node.path
            allocated=[]
            def tag_allocate(api,values):
                allocated.append(values[0])
                node=api.BaseTag(80 if values[0]!=9 else 81)
                node.custom=values[0]
                return node
            def tag_initialize(node,values):
                if node.custom!=values[0]:raise RuntimeError("constructor value mismatch")
            def tag_observe(doc,owner,node):return node.custom
            def expected(values):return values[0]
            rules={"attached_factories":{
                "fixture-tag":{"family":"tag","type":80,"owner":"object","owner_type":3,"review_id":"tag-v1",
                    "inputs":[{"type":"number","minimum":0,"maximum":10}],"allocate":tag_allocate,"initialize":tag_initialize,"expected":expected,"observe":tag_observe},
                "fixture-shader":{"family":"shader","type":60,"owner":"material","owner_type":4,"review_id":"shader-v1",
                    "inputs":[{"type":"string","minLength":1,"maxLength":40}],"initialize":shader_initialize,"expected":expected,"observe":shader_observe}}}
            options={"rules":{},"resource_rules":rules}
            identity=("a"*64,"fixture","b"*64)
            editor=ExternalEditor.open(c4d,source,root/"output",**options);owner=ExternalOwner(editor,identity)
            def call(operation,**args):return owner.invoke(editor.by_name[operation],args)
            info=call("inventory");mesh=info["objects"][1]["object_id"];material=info["materials"][0]["material_id"]
            tag={"owner_id":mesh,"factory":"fixture-tag","name":"Custom tag","values":[5]}
            shader={"owner_id":material,"factory":"fixture-shader","name":"Custom shader","values":["fixture"]}
            with self.assertRaises(Rejected):call("create_attached_resource",**tag)
            call("begin_edit_transaction")
            with self.assertRaises(Rejected):call("create_attached_resource",**{**tag,"values":[11]})
            self.assertEqual(allocated,[])
            with self.assertRaises(Rejected):call("create_attached_resource",**{**tag,"values":[9]})
            self.assertEqual(call("get_attached_resources",owner_id=mesh,factory="fixture-tag")["members"],[])
            call("create_attached_resource",**tag)
            self.assertEqual(allocated,[9,5])
            call("create_attached_resource",**shader)
            with self.assertRaises(Rejected):call("create_attached_resource",**tag)
            call("commit_edit_transaction")
            cp=ExternalCheckpoints(c4d,root/"cp",identity,policy_revision="attached-v1",editor_options=options)
            restored=cp.restore(cp.save(editor))
            self.assertEqual(restored.invoke(restored.by_name["get_attached_resources"],{"owner_id":mesh,"factory":"fixture-tag"})["members"][0]["state"],5)
            self.assertEqual(restored.invoke(restored.by_name["get_attached_resources"],{"owner_id":material,"factory":"fixture-shader"})["members"][0]["state"],"fixture")
            call("begin_edit_transaction")
            call("create_attached_resource",**{**tag,"name":"Temporary"})
            call("rollback_edit_transaction")
            self.assertEqual(len(call("get_attached_resources",owner_id=mesh,factory="fixture-tag")["members"]),1)
            owner.close()

if __name__=="__main__":unittest.main()
