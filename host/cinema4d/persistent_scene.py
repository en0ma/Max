"""Persistent isolated document with native command carrier and independent save verification."""
import copy
import json
import math
import os
from pathlib import Path
import runpy

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
PREVIEW=runpy.run_path(str(Path(__file__).with_name("preview.py")))

def cube_dimension_components(c4d,obj):
    """Independently read the actual nested SDK vector component IDs."""
    values=[]
    for axis in (c4d.VECTOR_X,c4d.VECTOR_Y,c4d.VECTOR_Z):
        partial=c4d.DescID(c4d.DescLevel(c4d.PRIM_CUBE_LEN),c4d.DescLevel(axis))
        value=obj[partial]
        if type(value) not in (float,int) or not math.isfinite(value) or not 1<=value<=10000 or int(value)!=value:
            raise RuntimeError("invalid nested cube dimension")
        values.append(int(value))
    return tuple(values)

def discover_reviewed_parameters(c4d,obj,specs):
    """Independent Python description enumeration; never call unknown getters."""
    relevant=[(tuple((getattr(c4d,i),getattr(c4d,t),creator) for i,t,creator in RPC["_SCENE_CATALOG"]["parameter_path"](p)),p)
              for p in specs.values() if obj.GetType()==getattr(c4d,p["object_symbol"])]
    if not relevant: return 0,0
    available=writable=0
    seen=set()
    description=obj.GetDescription(c4d.DESCFLAGS_DESC_NONE)
    if description is None: raise RuntimeError("description unavailable")
    for index,(metadata,descid,groupid) in enumerate(description):
        if index>=512: raise RuntimeError("description limit exceeded")
        depth=descid.GetDepth()
        if not 1<=depth<=16: continue
        actual=[descid[i] for i in range(depth)]
        matched=[p for path,p in relevant if len(path)==depth and all(
            level.id==ident and level.dtype==dtype and (creator==-1 or level.creator==creator)
            for level,(ident,dtype,creator) in zip(actual,path))]
        if not matched: continue
        if len(matched)!=1 or matched[0]["selector"] in seen or metadata is None: raise RuntimeError("ambiguous description")
        p=matched[0]
        seen.add(p["selector"])
        if metadata.GetBool(c4d.DESC_HIDE): continue
        bit=1<<(p["selector"]-1)
        available|=bit
        editable=metadata.GetData(c4d.DESC_EDITABLE)
        if editable is None or (type(editable) in (bool,int) and editable!=0): writable|=bit
    return available,writable

class LiveScene:
    def __init__(self,nonce,plugin_id,*,scene_path=None,receipt_path=None,preview_path=None):
        import c4d
        self.c4d=c4d
        self.nonce=nonce
        self.plugin_id=plugin_id
        self.scene_path=scene_path
        self.receipt_path=receipt_path
        self.preview_path=preview_path
        self.resume_pending=False
        self.import_provenance=None
        self.doc=c4d.documents.BaseDocument()
        self.root=c4d.BaseObject(c4d.Onull)
        if self.root is None: raise RuntimeError("scene root allocation failed")
        self.doc.InsertObject(self.root)
        c4d.documents.InsertBaseDocument(self.doc)
        c4d.documents.SetActiveDocument(self.doc)
        self.expected={}
        self.materials={}
        self.transaction=None
        self.preview=None
        self.doc.SetFps(24)
        self.closed=False
        self.seq=0
    @classmethod
    def resume(cls,nonce,plugin_id,checkpoint,*,scene_path,receipt_path,preview_path,discovery_persistence=None):
        import c4d
        from host.cinema4d.sessions import restore_expected, canonical
        self=cls.__new__(cls)
        self.c4d=c4d; self.nonce=nonce; self.plugin_id=plugin_id
        self.scene_path=scene_path; self.receipt_path=receipt_path; self.preview_path=preview_path
        self.resume_pending=True; self.closed=False; self.transaction=None; self.preview=None
        self.import_provenance=checkpoint.get("import_provenance")
        self.seq=checkpoint["sequence"]
        self.expected,self.materials=restore_expected(checkpoint)
        if "discovery" in checkpoint:
            if discovery_persistence is None:raise ValueError("discovery checkpoint requires local persistence policy")
            self.discovery_journal=discovery_persistence.journal(checkpoint["discovery"])
            if any(receiver not in self.expected for _,receiver in self.discovery_journal.entries):
                raise ValueError("discovery checkpoint receiver missing")
        self.doc=c4d.documents.LoadDocument(str(checkpoint["path"]),c4d.SCENEFILTER_OBJECTS|c4d.SCENEFILTER_MATERIALS,None)
        if self.doc is None: raise RuntimeError("checkpoint load failed")
        self.root=self.doc.GetFirstObject()
        try:
            self.verify(self.doc,"OmniBridge Composed Scene")
            if self.doc.GetFps()!=24 or canonical(self.edit_state())!=checkpoint["state"]:
                raise RuntimeError("checkpoint scene state mismatch")
            c4d.documents.InsertBaseDocument(self.doc)
            c4d.documents.SetActiveDocument(self.doc)
        except Exception:
            c4d.documents.KillDocument(self.doc)
            raise
        return self

    @classmethod
    def import_external(cls,nonce,plugin_id,path,*,scene_path,receipt_path,preview_path):
        import c4d
        from host.cinema4d.external_document import adopt_external
        self=cls.__new__(cls)
        self.c4d=c4d; self.nonce=nonce; self.plugin_id=plugin_id
        self.scene_path=scene_path; self.receipt_path=receipt_path; self.preview_path=preview_path
        self.resume_pending=True; self.closed=False; self.transaction=None; self.preview=None
        self.doc,self.root,self.expected,self.import_provenance=adopt_external(c4d,path)
        self.materials={}
        self.seq=max(self.expected)+1
        self.verify(self.doc,"OmniBridge Composed Scene")
        c4d.documents.InsertBaseDocument(self.doc)
        c4d.documents.SetActiveDocument(self.doc)
        return self

    def verify(self,doc,name,*,verify_discovery=True):
        c4d=self.c4d
        root=doc.GetFirstObject()
        if root is None or root.GetName()!=name or root.GetType()!=c4d.Onull or root.GetNext() is not None:
            raise RuntimeError("scene root mismatch")
        found_materials={}
        for material in doc.GetMaterials():
            name=material.GetName()
            if not name.startswith("Material ") or material.GetType()!=c4d.Mmaterial: raise RuntimeError("unexpected material")
            ident=int(name[9:])
            if ident in found_materials or ident not in self.materials: raise RuntimeError("material identity mismatch")
            color=material[c4d.MATERIAL_COLOR_COLOR]
            if not all(math.isclose(v,w/1000,rel_tol=0,abs_tol=1e-6) for v,w in zip((color.x,color.y,color.z),self.materials[ident])):
                raise RuntimeError("material color persistence mismatch")
            found_materials[ident]=material
        if set(found_materials)!=set(self.materials): raise RuntimeError("missing material")
        seen=set()
        kinds={1:c4d.Onull,2:c4d.Ocube,3:c4d.Osphere,4:c4d.Ocamera,5:c4d.Olight,6:c4d.Oextrude,7:c4d.Opolygon,8:c4d.Ospline,9:c4d.Obend}
        def visit(obj,parent):
            while obj is not None:
                key=obj.GetName()
                if not key.startswith("Object "): raise RuntimeError("unexpected object")
                ident=int(key[7:])
                if ident in seen or ident not in self.expected: raise RuntimeError("identity mismatch")
                seen.add(ident)
                item=self.expected[ident]
                pos=obj.GetRelPos()
                if item["parent"]!=parent or obj.GetType()!=kinds[item["kind"]] or (pos.x,pos.y,pos.z)!=item["position"]:
                    raise RuntimeError("scene hierarchy or transform mismatch")
                if item.get("dimensions") is not None:
                    size=obj[c4d.PRIM_CUBE_LEN]
                    if (size.x,size.y,size.z)!=item["dimensions"]: raise RuntimeError("scene parameter mismatch")
                for key,getter in (("rotation_mrad",obj.GetRelRot),("scale_permille",obj.GetRelScale)):
                    if key in item:
                        v=getter()
                        if not all(math.isclose(actual,expected/1000,rel_tol=0,abs_tol=1e-8) for actual,expected in zip((v.x,v.y,v.z),item[key])):
                            raise RuntimeError("scene rotation or scale mismatch")
                for parameter,value in item.get("scalar_parameters",{}).items():
                    spec=RPC["_SCENE_CATALOG"]["SCALAR_PARAMETERS"][parameter]
                    if not math.isclose(obj[getattr(c4d,spec["sdk_symbol"])]*spec["factor"],value,rel_tol=0,abs_tol=1e-5): raise RuntimeError("scalar parameter persistence mismatch")
                for parameter,value in item.get("boolean_parameters",{}).items():
                    spec=RPC["_SCENE_CATALOG"]["BOOLEAN_PARAMETERS"][parameter]
                    if bool(obj[getattr(c4d,spec["sdk_symbol"])])!=value: raise RuntimeError("boolean persistence mismatch")
                if "keys" in item:
                    for frame,value in item["keys"].items():
                        track=obj.FindCTrack(c4d.DescID(c4d.DescLevel(c4d.PRIM_SPHERE_RAD,c4d.DTYPE_REAL,0)))
                        key=track.GetCurve().FindKey(c4d.BaseTime(frame,24)) if track else None
                        if not key or key["key"].GetValue()!=value: raise RuntimeError("keyframe persistence mismatch")
                tag=obj.GetTag(c4d.Ttexture)
                assignment=item.get("material")
                if assignment is not None:
                    if tag is None or tag.GetMaterial() is None or tag.GetMaterial().GetName()!=found_materials[assignment].GetName(): raise RuntimeError("material assignment persistence mismatch")
                elif tag is not None: raise RuntimeError("unexpected texture tag")
                if "points" in item:
                    points=[(v.x,v.y,v.z) for v in obj.GetAllPoints()]
                    if points!=item["points"]: raise RuntimeError("point persistence mismatch")
                    if item["kind"]==7:
                        polygons=[(p.a,p.b,p.c,p.d) for p in obj.GetAllPolygons()]
                        if polygons!=[(*t,t[-1]) for t in item["faces"]]: raise RuntimeError("triangle persistence mismatch")
                visit(obj.GetDown(),ident)
                obj=obj.GetNext()
        visit(root.GetDown(),0)
        if seen!=set(self.expected): raise RuntimeError("missing objects")
        journal=getattr(self,"discovery_journal",None)
        if verify_discovery and journal is not None:journal.verify(doc)
    def edit_state(self):
        c4d=self.c4d
        def vector(v): return (v.x,v.y,v.z)
        state={}
        def walk(obj):
            while obj is not None:
                ident=int(obj.GetName()[7:])
                row=self.expected[ident]
                data={"position":vector(obj.GetRelPos()),"rotation":vector(obj.GetRelRot()),"scale":vector(obj.GetRelScale())}
                if row["kind"]==2: data["dimensions"]=vector(obj[c4d.PRIM_CUBE_LEN])
                for name,spec in RPC["_SCENE_CATALOG"]["SCALAR_PARAMETERS"].items():
                    if obj.GetType()==getattr(c4d,spec["object_symbol"]):
                        data[name]=obj[getattr(c4d,spec["sdk_symbol"])]
                for name,spec in RPC["_SCENE_CATALOG"]["BOOLEAN_PARAMETERS"].items():
                    if obj.GetType()==getattr(c4d,spec["object_symbol"]):
                        data[name]=bool(obj[getattr(c4d,spec["sdk_symbol"])])
                data["kind"]=obj.GetType()
                data["parent"]=obj.GetUp().GetName() if obj.GetUp()!=self.root else "root"
                if row["kind"] in (7,8): data["points"]=[vector(v) for v in obj.GetAllPoints()]
                if row["kind"]==7: data["faces"]=[(p.a,p.b,p.c,p.d) for p in obj.GetAllPolygons()]
                tag=obj.GetTag(c4d.Ttexture)
                data["material"]=tag.GetMaterial().GetName() if tag and tag.GetMaterial() else None
                track=obj.FindCTrack(c4d.DescID(c4d.DescLevel(c4d.PRIM_SPHERE_RAD,c4d.DTYPE_REAL,0))) if row["kind"]==3 else None
                curve=track.GetCurve() if track else None
                data["keys"]=[(curve.GetKey(i).GetTime().GetFrame(24),curve.GetKey(i).GetValue()) for i in range(curve.GetKeyCount())] if curve else []
                state[ident]=data
                walk(obj.GetDown())
                obj=obj.GetNext()
        walk(self.root.GetDown())
        materials={m.GetName():vector(m[c4d.MATERIAL_COLOR_COLOR]) for m in self.doc.GetMaterials()}
        return state,materials

    def find_object(self,ident):
        def find(node):
            while node is not None:
                if node.GetName()=="Object "+str(ident): return node
                child=find(node.GetDown())
                if child is not None: return child
                node=node.GetNext()
            return None
        return find(self.root.GetDown())

    def _exchange_discovery(self,raw):
        """Trusted owner adapter for an explicitly installed discovery policy.
        Only the binary-bound discovery dispatcher should use this method.
        """
        from host.cinema4d.native_wire import HEADER,MAX_REQUEST,MAX_RESPONSE,decode_result
        from host.cinema4d.command_adapter import CommandContract,command_handler
        if self.closed or self.transaction is not None or type(raw) is not bytes or not 32<=len(raw)<=MAX_REQUEST:
            raise RuntimeError("discovery scene unavailable")
        magic,seq,signature,receiver,count=HEADER.unpack_from(raw)
        if (magic!=b"OB03" or seq!=self.seq+1 or seq>RPC["SCENE_MAX"] or receiver not in self.expected
            or count>6 or raw[29:32]!=b"\0\0\0"):
            raise ValueError("invalid discovery request context")
        self.c4d.documents.SetActiveDocument(self.doc)
        if self.c4d.documents.GetActiveDocument()!=self.doc:raise RuntimeError("active document mismatch")
        prefix="OmniBridge Resume Challenge " if self.resume_pending else "OmniBridge Session Challenge "
        challenge=prefix+self.nonce+" "+raw.hex()
        receipt_prefix="OmniBridge Session Response "+self.nonce+" "
        try:
            self.root.SetName(challenge)
            self.resume_pending=False
            self.seq=seq
            contract=CommandContract(self.plugin_id,"OmniBridge Native Probe",
                lambda doc,args:not args and self.root.GetName()==challenge,
                lambda doc,args:self.root.GetName(),
                lambda doc,args,before,after:before==challenge and after.startswith(receipt_prefix) and after!=before,
                lambda doc,args,after:{"receipt":after})
            handler=command_handler(self.c4d,self.doc,contract)
            if not handler.validate({}):raise RuntimeError("native discovery command unavailable")
            name=handler.execute({})["receipt"]
            if not name.startswith(receipt_prefix) or not 64<=len(name)-len(receipt_prefix)<=2*MAX_RESPONSE:
                raise RuntimeError("native discovery receipt missing")
            response=bytes.fromhex(name[len(receipt_prefix):])
            decode_result(raw,response)
            # The dispatcher records a newly verified value after the call.
            self.verify(self.doc,name,verify_discovery=False)
            return response
        except Exception:
            self.closed=True
            raise

    def execute(self,raw):
        if self.closed: raise RuntimeError("closed scene")
        op=RPC["scene_validate"](raw,self.seq+1)
        if op==10 and getattr(self,"discovery_writes_uncheckpointed",False):
            raise ValueError("discovery writes require independent checkpoint verification")
        self.seq+=1
        _,_,_,ident,x,y,z,index,_=RPC["REQ"].unpack(raw)
        self.c4d.documents.SetActiveDocument(self.doc)
        if self.c4d.documents.GetActiveDocument()!=self.doc: raise RuntimeError("active document mismatch")
        prefix="OmniBridge Resume Challenge " if self.resume_pending else "OmniBridge Session Challenge "
        from host.cinema4d.native_wire import managed_request,managed_response
        native=managed_request(raw,RPC)
        self.root.SetName(prefix+self.nonce+" "+native.hex())
        self.resume_pending=False
        from host.cinema4d.command_adapter import CommandContract, command_handler
        challenge=self.root.GetName()
        receipt_prefix="OmniBridge Session Response "+self.nonce+" "
        contract=CommandContract(self.plugin_id,"OmniBridge Native Probe",
            lambda doc,args: not args and self.root.GetName()==challenge,
            lambda doc,args:self.root.GetName(),
            lambda doc,args,before,after: before==challenge and after.startswith(receipt_prefix) and after!=before,
            lambda doc,args,after:{"receipt":after})
        handler=command_handler(self.c4d,self.doc,contract)
        if not handler.validate({}): raise RuntimeError("native command unavailable")
        name=handler.execute({})["receipt"]
        prefix="OmniBridge Session Response "+self.nonce+" "
        if not name.startswith(prefix) or not 48<=len(name)-len(prefix)<=256: raise RuntimeError("native session receipt missing")
        response=managed_response(raw,native,bytes.fromhex(name[len(prefix):]),RPC)
        status,result=RPC["scene_response"](raw,response)
        if not status:
            if op in RPC["_SCENE_CATALOG"]["NUMERIC_READS"]:
                _,cls,method,ret,wire,field,count,lo,hi,receiver=RPC["_SCENE_CATALOG"]["NUMERIC_READS"][op]
                if receiver=="frame24":
                    expected=(self.c4d.BaseTime(x,24).Get(),)
                elif receiver=="container":
                    obj=self.find_object(ident)
                    p=RPC["_SCENE_CATALOG"]["scalar_parameter"](x)
                    if obj is None or p is None or obj.GetType()!=getattr(self.c4d,p["object_symbol"]):
                        raise RuntimeError("missing stored parameter receiver")
                    value=obj.GetDataInstance()[getattr(self.c4d,p["sdk_symbol"])]
                    if type(value) not in (float,int): raise RuntimeError("unexpected stored parameter type")
                    expected=(value,)
                else:
                    obj=self.find_object(ident)
                    if obj is None: raise RuntimeError("missing numeric receiver")
                    matrix=getattr(obj,method)()
                    expected=tuple(value for v in (matrix.off,matrix.v1,matrix.v2,matrix.v3) for value in (v.x,v.y,v.z))
                if len(expected)!=len(result) or any(not math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) for a,b in zip(expected,result)):
                    raise RuntimeError("independent native numeric readback mismatch")
            elif op==53:
                if result!=(1,0,0): raise RuntimeError("reflection conformance receipt mismatch")
                self.verify(self.doc,name)
            elif op==48:
                obj=self.find_object(ident)
                if obj is None: raise RuntimeError("missing description receiver")
                kind=self.expected[ident]["kind"]
                available,writable=discover_reviewed_parameters(self.c4d,obj,RPC["_SCENE_CATALOG"]["PARAMETERS"])
                if result!=(kind,available,writable): raise RuntimeError("independent description readback mismatch")
            elif op in RPC["_SCENE_CATALOG"]["RESOURCE_READS"]:
                _,method=RPC["_SCENE_CATALOG"]["RESOURCE_READS"][op]
                obj=self.find_object(ident)
                if obj is None: raise RuntimeError("missing resource receiver")
                target=getattr(obj,method)()
                if target is None or target==self.root:
                    expected_id=0
                else:
                    target_name=target.GetName()
                    if not target_name.startswith("Object "): raise RuntimeError("foreign resource returned")
                    expected_id=int(target_name[7:])
                    if self.find_object(expected_id)!=target: raise RuntimeError("unmanaged resource returned")
                if result!=(expected_id,0,0): raise RuntimeError("independent resource readback mismatch")
            elif op in RPC["_SCENE_CATALOG"]["SCALAR_READS"]:
                _,cls,method,kinds,_,_,_=RPC["_SCENE_CATALOG"]["SCALAR_READS"][op]
                if kinds is None:
                    receiver=self.doc
                else:
                    receiver=self.find_object(ident)
                if receiver is None or result!=(getattr(receiver,method)(),0,0):
                    raise RuntimeError("independent native scalar readback mismatch")
            elif op==36:
                camera=self.find_object(ident)
                if camera is None: raise RuntimeError("missing preview camera")
                self.preview=PREVIEW["render_latest"](self.doc,camera,self.preview_path or os.environ["OMNI_PREVIEW_PNG"],x,y,self.preview)
                self.verify(self.doc,name)
                print("OmniBridge: preview rendered and decoded",flush=True)
            elif op==33:
                if self.transaction is not None: raise RuntimeError("nested transaction")
                self.transaction=(copy.deepcopy(self.expected),copy.deepcopy(self.materials),self.edit_state())
            elif op==34:
                if self.transaction is None: raise RuntimeError("missing transaction")
                self.transaction=None
                self.verify(self.doc,name)
            elif op==35:
                if self.transaction is None: raise RuntimeError("missing transaction")
                self.expected,self.materials,before=self.transaction
                self.transaction=None
                if self.edit_state()!=before: raise RuntimeError("undo state mismatch")
                self.verify(self.doc,name)
            elif op==31:
                self.expected[ident].setdefault("keys",{})[y]=z
            elif op==4:
                i,k,p=result
                if i!=self.seq or i in self.expected or (k,p)!=(ident,x): raise RuntimeError("create mismatch")
                self.expected[i]={"kind":k,"parent":p,"position":(0,0,0),"dimensions":None}
            elif op in (19,20):
                i,k,p=result
                self.expected[i]={"kind":k,"parent":p,"position":(0,0,0),"dimensions":None,
                                  "points":[(10*j,j*j,0) for j in range(x)],
                                  "faces":[(0,j+1,j+2) for j in range(y)]}
            elif op==26:
                self.materials[result[0]]=(x,y,z)
            elif op==27:
                self.materials[ident]=result
            elif op==29:
                self.expected[ident]["material"]=result[0]
            elif op==50:
                if self.expected[ident].get("material")!=x or result!=(x,0,0):
                    raise RuntimeError("material detach receipt mismatch")
                del self.expected[ident]["material"]
                self.verify(self.doc,name)
            elif op==21:
                self.expected[ident]["points"][index]=tuple(v-10000 for v in result)
            elif op==23:
                self.expected[ident]["faces"][index]=result
            elif op==5:
                if result!=(x,y,z): raise RuntimeError("position response mismatch")
                self.expected[ident]["position"]=tuple(v-10000 for v in result)
            elif op in (7,8):
                obj=self.find_object(ident)
                if obj is None or cube_dimension_components(self.c4d,obj)!=result:
                    raise RuntimeError("independent nested cube dimension mismatch")
                if op==7:
                    if result!=(x,y,z): raise RuntimeError("size response mismatch")
                    self.expected[ident]["dimensions"]=result
            elif op in (12,14):
                key,bias=("rotation_mrad",1000) if op==12 else ("scale_permille",0)
                if result!=(x,y,z): raise RuntimeError("transform response mismatch")
                self.expected[ident][key]=tuple(v-bias for v in result)
            elif op in (51,52):
                parameter=next(k for k,p in RPC["_SCENE_CATALOG"]["BOOLEAN_PARAMETERS"].items() if p["selector"]==x)
                p=RPC["_SCENE_CATALOG"]["BOOLEAN_PARAMETERS"][parameter]
                obj=self.find_object(ident)
                if obj is None or bool(obj[getattr(self.c4d,p["sdk_symbol"])])!=bool(result[1]):
                    raise RuntimeError("independent Boolean readback mismatch")
                if op==51: self.expected[ident].setdefault("boolean_parameters",{})[parameter]=bool(y)
            elif op in (17,18):
                parameter=next(k for k,p in RPC["_SCENE_CATALOG"]["SCALAR_PARAMETERS"].items() if p["selector"]==x)
                p=RPC["_SCENE_CATALOG"]["SCALAR_PARAMETERS"][parameter]
                obj=self.find_object(ident)
                if obj is None or not math.isclose(obj[getattr(self.c4d,p["sdk_symbol"])]*p["factor"],result[1],rel_tol=0,abs_tol=1e-5):
                    raise RuntimeError("independent scalar readback mismatch")
                if op==17:
                    if result!=(x,y,0): raise RuntimeError("scalar response mismatch")
                    self.expected[ident].setdefault("scalar_parameters",{})[parameter]=y
            elif op==16:
                removed={ident}
                while True:
                    more={i for i,item in self.expected.items() if item["parent"] in removed}
                    if more<=removed: break
                    removed.update(more)
                if ident not in self.expected or result!=(ident,len(removed),0) or len(removed)!=x:
                    raise RuntimeError("subtree deletion response mismatch")
                for i in removed: del self.expected[i]
                self.verify(self.doc,name)
            elif op==49:
                if result!=(ident,0,0) or ident not in self.materials or any(item.get("material")==ident for item in self.expected.values()):
                    raise RuntimeError("material deletion response mismatch")
                del self.materials[ident]
                self.verify(self.doc,name)
            elif op==10:
                self.closed=True
                if result!=(len(self.expected),0,0): raise RuntimeError("count mismatch")
                self.verify(self.doc,name)
                self.root.SetName("OmniBridge Composed Scene")
                scene=Path(self.scene_path or os.environ["OMNI_COMPOSED_SCENE"])
                if scene.exists(): raise RuntimeError("scene output already exists")
                c4d=self.c4d
                if not c4d.documents.SaveDocument(self.doc,str(scene),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
                    raise RuntimeError("scene save failed")
                loaded=c4d.documents.LoadDocument(str(scene),c4d.SCENEFILTER_OBJECTS|c4d.SCENEFILTER_MATERIALS,None)
                if loaded is None: raise RuntimeError("scene reopen failed")
                try:self.verify(loaded,"OmniBridge Composed Scene")
                finally:c4d.documents.KillDocument(loaded)
                Path(self.receipt_path or os.environ["OMNI_COMPOSED_RECEIPT"]).write_text(json.dumps({"nonce":self.nonce,"objects":len(self.expected),"materials":len(self.materials),"calls":self.seq,"saved":True,"reopened":True,"preview":self.preview}),encoding="utf-8")
                self.discovery_save_verified=True
                print("OmniBridge: composed scene saved and reopened",flush=True)
            journal=getattr(self,"discovery_journal",None)
            if journal is not None:journal.verify(self.doc)
        return response
