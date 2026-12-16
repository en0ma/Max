"""Owner-thread document-preserving external scene editing.

Keep the SDK-loaded document intact: no synthetic root, renaming, topology
reconstruction, frame-rate conversion or execution of arbitrary SDK names.
Unknown nodes remain in the document. Only explicit reviewed edit families
are exposed; plugin-specific semantics and external assets are not certified.
"""
import hashlib
import json
import math
from pathlib import Path
import secrets
import tempfile
from threading import get_ident
from capability_registry.scene_catalog import PARAMETERS
from host.cinema4d.sdk_properties import (PREFIX as PROPERTY_PREFIX,property_id,description_rows,
    reviewed_names,direct_read_rule,compile_symbolic_rules)
from host.cinema4d.external_document import load_external,inventory,matrix
from host.cinema4d.sessions import digest,canonical

class Rejected(ValueError): pass

from capability_registry.external_catalog import MAX_GEOMETRY,VECTOR,VALUE,SCHEMAS,contracts

def validate_value(value,schema):
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            try: return validate_value(value,sub)
            except Rejected: pass
        raise Rejected("invalid parameter value")
    t=schema["type"]
    if t=="null":
        if value is not None:raise Rejected("invalid null")
        return value
    if t=="number":
        if type(value) not in (int,float) or not math.isfinite(value) or not schema.get("minimum",-1e9)<=value<=schema.get("maximum",1e9): raise Rejected("invalid numeric value")
        return value
    if t=="integer":
        if type(value) is not int or not schema["minimum"]<=value<=schema["maximum"]: raise Rejected("invalid integer")
    elif t=="boolean":
        if type(value) is not bool: raise Rejected("invalid Boolean")
    elif t=="string":
        if not isinstance(value,str) or not schema.get("minLength",0)<=len(value)<=schema.get("maxLength",4096) or "\0" in value: raise Rejected("invalid text")
    elif t=="array":
        if type(value) is not list or not schema["minItems"]<=len(value)<=schema["maxItems"]: raise Rejected("invalid array")
        return [validate_value(v,schema["items"]) for v in value]
    elif t=="object":
        if type(value) is not dict or set(value)!=set(schema["properties"]):raise Rejected("invalid object fields")
        return {k:validate_value(value[k],sub) for k,sub in schema["properties"].items()}
    else:
        raise Rejected("unsupported schema")
    if "enum" in schema and value not in schema["enum"]: raise Rejected("unsupported enum value")
    return value

def vec(v): return [float(v.x),float(v.y),float(v.z)]
def close(a,b):
    if isinstance(a,list) and isinstance(b,list): return len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))
    if type(a) in (int,float) and type(b) in (int,float): return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-7)
    return type(a)==type(b) and a==b

def topology(doc):
    rows,_,materials=inventory(doc)
    return [(r["id"],r["parent"],r["type"],r["tags"],r["tracks"]) for _,r in rows],[(r["type"],r["name"]) for r in materials]

def observed_state(doc,c4d=None):
    rows,_,materials=inventory(doc)
    objects=[]
    total=0
    key_total=0
    for obj,r in rows:
        state={**r,"matrix":matrix(obj.GetMg())}
        if callable(getattr(obj,"GetAllPoints",None)):
            count=obj.GetPointCount()
            total+=count
            if count<0 or total>MAX_GEOMETRY: raise Rejected("observed geometry budget")
            points=obj.GetAllPoints()
            if len(points)!=count: raise RuntimeError("point count changed")
            state["point_sha256"]=hashlib.sha256(json.dumps([vec(v) for v in points],allow_nan=False,separators=(",",":")).encode()).hexdigest()
        if c4d is not None and hasattr(c4d,"SplineObject") and isinstance(obj,c4d.SplineObject):
            segment_count=obj.GetSegmentCount()
            total+=segment_count
            if segment_count<0 or total>MAX_GEOMETRY:raise Rejected("observed spline segment budget")
            state["spline"]={"interpolation":obj.GetInterpolationType(),"closed":bool(obj.IsClosed()),
                "segments":[obj.GetSegment(i) for i in range(segment_count)]}
        if callable(getattr(obj,"GetAllPolygons",None)):
            count=obj.GetPolygonCount()
            total+=count
            if count<0 or total>MAX_GEOMETRY: raise Rejected("observed geometry budget")
            polygons=obj.GetAllPolygons()
            if len(polygons)!=count: raise RuntimeError("polygon count changed")
            state["polygon_sha256"]=hashlib.sha256(json.dumps([(p.a,p.b,p.c,p.d) for p in polygons],separators=(",",":")).encode()).hexdigest()
            if callable(getattr(obj,"GetPolygonTranslationMap",None)):
                count,groups=obj.GetPolygonTranslationMap()
                state["ngon_groups"]=[count,list(groups)]
        if c4d is not None and hasattr(c4d,"CTRACK_CATEGORY_VALUE"):
            tracks=[]
            for track in obj.GetCTracks():
                path=track.GetDescriptionID()
                record={"path":[[path[i].id,path[i].dtype,path[i].creator] for i in range(path.GetDepth())],
                        "category":track.GetTrackCategory()}
                if record["category"]==c4d.CTRACK_CATEGORY_VALUE:
                    curve=track.GetCurve()
                    keys=[]
                    if curve is not None:
                        key_total+=curve.GetKeyCount()
                        if key_total>100000: raise Rejected("observed animation budget")
                        for i in range(curve.GetKeyCount()):
                            k=curve.GetKey(i)
                            entry=[k.GetTime().Get(),k.GetValue(),k.GetInterpolation()]
                            if k.GetInterpolation()==c4d.CINTERPOLATION_SPLINE:
                                entry.extend((k.GetTimeLeft().Get(),k.GetTimeRight().Get(),k.GetValueLeft(),k.GetValueRight()))
                            keys.append(entry)
                    record["keys"]=keys
                tracks.append(record)
            state["animation"]=tracks
        if c4d is not None and hasattr(c4d,"Tuvw"):
            uv=[]
            for tag in obj.GetTags():
                if tag.GetType()!=c4d.Tuvw: continue
                count=tag.GetDataCount()
                total+=count*4
                if count<0 or total>MAX_GEOMETRY: raise Rejected("observed UV budget")
                data=[]
                for i in range(count):
                    corners=tag.GetSlow(i)
                    data.append([vec(corners[k]) for k in ("a","b","c","d")])
                uv.append(hashlib.sha256(json.dumps(data,allow_nan=False,separators=(",",":")).encode()).hexdigest())
            state["uv"]=uv
        objects.append(state)
    if c4d is not None and hasattr(c4d,"Mmaterial") and hasattr(c4d,"MATERIAL_COLOR_COLOR"):
        for material,row in zip(doc.GetMaterials(),materials):
            if material.GetType()==c4d.Mmaterial:
                row["color"]=vec(material[c4d.MATERIAL_COLOR_COLOR])
                if hasattr(c4d,"MATERIAL_COLOR_SHADER") and hasattr(c4d,"MATERIAL_USE_COLOR"):
                    shader=material[c4d.MATERIAL_COLOR_SHADER]
                    row["color_channel"]={"enabled":bool(material[c4d.MATERIAL_USE_COLOR]),
                        "shader_type":shader.GetType() if shader is not None else None}
    if c4d is not None and hasattr(c4d,"Ttexture"):
        native_materials=doc.GetMaterials()
        for (obj,_),state in zip(rows,objects):
            links=[]
            for tag in obj.GetTags():
                if tag.GetType()!=c4d.Ttexture:continue
                linked=tag.GetMaterial()
                matches=[i for i,material in enumerate(native_materials) if material==linked] if linked is not None else []
                if linked is not None and len(matches)!=1:raise Rejected("unresolved texture material link")
                links.append({"material_index":matches[0]+1 if matches else 0,
                              "restriction":str(tag[c4d.TEXTURETAG_RESTRICTION])})
            state["texture_links"]=links
    result={"fps":doc.GetFps(),"objects":objects,"materials":materials}
    if c4d is not None and hasattr(c4d,"RDATA_XRES") and callable(getattr(doc,"GetActiveRenderData",None)):
        rd=doc.GetActiveRenderData()
        if rd is not None:
            result["render"]={k:rd[getattr(c4d,k)] for k in ("RDATA_XRES","RDATA_YRES","RDATA_RENDERENGINE","RDATA_MULTIPASS_ENABLE") if hasattr(c4d,k)}
    return canonical(result)

def parameter_rules(c4d):
    """Default explicit reviewed fields, in native units rather than wire quantization."""
    rules={name:{"type":getattr(c4d,p["object_symbol"]),"path":((getattr(c4d,p["sdk_symbol"]),
            getattr(c4d,{"Float":"DTYPE_REAL","Int32":"DTYPE_LONG","Vector":"DTYPE_VECTOR","Bool":"DTYPE_BOOL"}[p["native_type"]]),-1),),
            "codec":p["native_type"],"minimum":p["minimum"]/p["factor"],"maximum":p["maximum"]/p["factor"]}
            for name,p in PARAMETERS.items()}
    rules.update(creative_parameter_rules(c4d))
    return rules

def creative_parameter_rules(c4d):
    """Explicit reviewed description families, not arbitrary caller IDs.
    
    Only install a rule when the corresponding SDK symbols are available.
    Native reads may report other enum choices; writes are restricted to the
    declared subset. Actual description metadata still gates each invocation.
    """
    fields=(
        ("extrude.offset","Oextrude","EXTRUDEOBJECT_EXTRUSIONOFFSET","Float",0.01,100000,()),
        ("extrude.direction","Oextrude","EXTRUDEOBJECT_DIRECTION","Int32",0,2147483647,
            ("EXTRUDEOBJECT_DIRECTION_X","EXTRUDEOBJECT_DIRECTION_Y","EXTRUDEOBJECT_DIRECTION_Z")),
        ("mograph.mode","Omgcloner","ID_MG_MOTIONGENERATOR_MODE","Int32",0,2147483647,
            ("ID_MG_MOTIONGENERATOR_MODE_LINEAR",)),
        ("mograph.count","Omgcloner","MG_LINEAR_COUNT","Int32",1,128,()),
        ("mograph.step_mode","Omgcloner","MG_LINEAR_MODE","Int32",0,2147483647,
            ("MG_LINEAR_MODE_STEP",)),
        ("mograph.position","Omgcloner","MG_LINEAR_OBJECT_POSITION","Vector",-100000,100000,()),
        ("bend.keep_length","Obend","BENDOBJECT_KEEPYAXIS","Bool",0,1,()),
        ("effector.strength","Omgplain","ID_MG_BASEEFFECTOR_STRENGTH","Float",0,1,()),
        ("effector.position_active","Omgplain","ID_MG_BASEEFFECTOR_POSITION_ACTIVE","Bool",0,1,()),
        ("effector.position","Omgplain","ID_MG_BASEEFFECTOR_POSITION","Vector",-100000,100000,()),
        ("effector.rotation_active","Omgplain","ID_MG_BASEEFFECTOR_ROTATE_ACTIVE","Bool",0,1,()),
        ("effector.rotation","Omgplain","ID_MG_BASEEFFECTOR_ROTATION","Vector",-6.283185307,6.283185307,()),
        ("joint.length","Ojoint","ID_CA_JOINT_OBJECT_LENGTH","Float",.01,100000,()),
        ("light.shadow_type","Olight","LIGHT_SHADOWTYPE","Int32",0,2147483647,
            ("LIGHT_SHADOWTYPE_NONE","LIGHT_SHADOWTYPE_SOFT","LIGHT_SHADOWTYPE_HARD","LIGHT_SHADOWTYPE_AREA")),
        ("material.color_brightness","Mmaterial","MATERIAL_COLOR_BRIGHTNESS","Float",0,1,()),
        ("material.luminance","Mmaterial","MATERIAL_USE_LUMINANCE","Bool",0,1,()),
        ("material.luminance_color","Mmaterial","MATERIAL_LUMINANCE_COLOR","Vector",0,1,()),
        ("light.color","Olight","LIGHT_COLOR","Vector",0,1,()),
        ("light.intensity_permille","Olight","LIGHT_BRIGHTNESS","Float",.001,1,()),
        ("light.type","Olight","LIGHT_TYPE","Int32",0,2147483647,
            ("LIGHT_TYPE_OMNI","LIGHT_TYPE_SPOT","LIGHT_TYPE_AREA","LIGHT_TYPE_DISTANT")),
    )
    rules,_=compile_symbolic_rules(c4d,fields)
    return rules

class ExternalEditor:
    def __init__(self,c4d,doc,workspace,source_hash,*,rules=None,node_rules=None,assets=None,resource_rules=None,source_path=None,description_read_types=(),native_reader_policy=(),native_writer_policy=(),native_call_policy=()):
        self.c4d=c4d; self.doc=doc; self.workspace=Path(workspace).resolve()
        self.workspace.mkdir(parents=True,exist_ok=True)
        self.source_hash=source_hash; self.source_path=source_path
        self.namespace=secrets.token_hex(16); self.owner=get_ident()
        self.rules=parameter_rules(c4d) if rules is None else dict(rules)
        self.description_read_types=frozenset(description_read_types)
        if any(type(kind) is not int for kind in self.description_read_types):
            raise ValueError("invalid trusted description receiver policy")
        self.node_rules=dict(node_rules or {})
        # Trusted embedding installs reviewed resource and reference policy.
        # The caller never provides a plugin ID or a Python callback.
        self.resource_rules=dict(resource_rules or {})
        # Local embedding provisions explicit paths. Remote input is a token.
        self.assets={}
        for token,path in (assets or {}).items():
            path=Path(path)
            if not isinstance(token,str) or not token or not path.is_file() or path.is_symlink(): raise ValueError("invalid provisioned asset")
            path=path.resolve()
            self.assets[token]=(path,digest(path))
        import copy
        self.native_reader_policy=copy.deepcopy(native_reader_policy)
        self.native_writer_policy=copy.deepcopy(native_writer_policy)
        self.native_call_policy=copy.deepcopy(native_call_policy)
        self.rows={r["id"]:r for r in contracts(self.native_reader_policy,self.native_writer_policy,self.native_call_policy)}
        self.by_name={r["name"]:r["id"] for r in self.rows.values()}
        self.initial_topology=topology(doc)
        self.object_order=list(range(1,len(inventory(doc)[0])+1))
        self.next_object_id=len(self.object_order)+1
        self.material_order=list(range(1,len(doc.GetMaterials())+1))
        self.next_material_id=len(self.material_order)+1
        self.edited={}; self.transaction=None; self.uncertain=False; self.closed=False
        self.before_edits={}
        from host.cinema4d.resource_leases import ResourceLeases
        self.resource_leases=ResourceLeases(self)
        from host.cinema4d.native_call_family import review
        for row in self.rows.values():
            if row.get("native_call_family"):review(self,row)

    @classmethod
    def new(cls,c4d,workspace,*,fps=24,**kwargs):
        if type(fps) is not int or not 1<=fps<=120: raise Rejected("document FPS bounds")
        doc=c4d.documents.BaseDocument()
        if doc is None: raise RuntimeError("document allocation failed")
        doc.SetFps(fps)
        if doc.GetFps()!=fps: raise RuntimeError("document FPS readback failed")
        return cls(c4d,doc,workspace,None,**kwargs)

    @classmethod
    def open(cls,c4d,path,workspace,**kwargs):
        doc,sha=load_external(c4d,path)
        return cls(c4d,doc,workspace,sha,source_path=Path(path).resolve(),**kwargs)

    def check(self):
        if get_ident()!=self.owner: raise RuntimeError("external document owner thread required")
        if self.closed: raise Rejected("external scene closed")
    def oid(self,i,material=False): return self.namespace+(":m" if material else ":")+str(i)
    def locate(self,ident,material=False,doc=None):
        if not isinstance(ident,str): raise Rejected("invalid resource identity")
        prefix=self.namespace+(":m" if material else ":")
        if not ident.startswith(prefix) or not ident[len(prefix):].isdigit(): raise Rejected("foreign resource identity")
        n=int(ident[len(prefix):])
        doc=self.doc if doc is None else doc
        if topology(doc)!=self.initial_topology: raise RuntimeError("external scene topology changed")
        nodes=doc.GetMaterials() if material else [obj for obj,_ in inventory(doc)[0]]
        order=self.material_order if material else self.object_order
        if n not in order or len(nodes)!=len(order) or ident!=self.oid(n,material): raise Rejected("stale resource identity")
        return nodes[order.index(n)]

    def describe(self):
        self.check()
        rows,_,materials=inventory(self.doc)
        return {"session_id":self.namespace,**({"document_id":self.namespace+":d"} if self.native_call_policy else {}),
                "source_sha256":self.source_hash,"fps":self.doc.GetFps(),
                "objects":[{**r,"id":self.object_order[r["id"]-1],"parent":self.object_order[r["parent"]-1] if r["parent"] else 0,
                            "object_id":self.oid(self.object_order[r["id"]-1]),"parent_id":self.oid(self.object_order[r["parent"]-1]) if r["parent"] else ""} for _,r in rows],
                "materials":[{**r,"material_id":self.oid(i,True)} for i,r in zip(self.material_order,materials)]}

    def _refresh_order(self,previous):
        """Map SDK object equality to stable IDs; never infer identity from a name."""
        rows,_,_=inventory(self.doc)
        order=[]
        for obj,_ in rows:
            found=[ident for ident,old in previous if obj==old]
            if len(found)!=1 or found[0] in order: raise RuntimeError("unexpected object identity after edit")
            order.append(found[0])
        if len(order)!=len(previous): raise RuntimeError("object identity lost")
        self.object_order=order
        self.initial_topology=topology(self.doc)

    def _branch(self,obj):
        nodes=[obj]
        child=obj.GetDown()
        while child is not None:
            nodes.extend(self._branch(child))
            child=child.GetNext()
        return nodes

    def _create_linear_spline(self,args):
        points,closed=args["points"],args["closed"]
        if closed and len(points)<3:raise Rejected("closed spline needs at least three points")
        if any(a==b for a,b in zip(points,points[1:])) or (closed and points[0]==points[-1]):
            raise Rejected("duplicate consecutive spline points")
        parent=self.locate(args["parent_id"]) if args["parent_id"] else None
        previous=list(zip(self.object_order,[o for o,_ in inventory(self.doc)[0]]))
        if len(previous)>=4096:raise Rejected("object limit")
        c4d=self.c4d
        spline=c4d.SplineObject(len(points),c4d.SPLINETYPE_LINEAR)
        if (spline is None or spline.GetDocument() is not None or spline.GetDown() is not None or
            spline.GetPointCount()!=len(points) or spline.GetInterpolationType()!=c4d.SPLINETYPE_LINEAR):
            raise Rejected("spline allocation failed")
        spline.SetName(args["name"])
        spline.SetAllPoints([c4d.Vector(*p) for p in points])
        spline[c4d.SPLINEOBJECT_CLOSED]=closed
        spline.Message(c4d.MSG_UPDATE)
        try:
            self.doc.InsertObject(spline,parent=parent)
            ident=self.next_object_id;self.next_object_id+=1
            self._refresh_order([*previous,(ident,spline)])
            base={"object_id":self.oid(ident)}
            actual=self._read("get_linear_spline",base)
            if (spline.GetName()!=args["name"] or spline.GetDocument()!=self.doc or spline.GetUp()!=parent or
                not close(actual["points"],points) or actual["closed"]!=closed):
                raise RuntimeError("spline creation readback mismatch")
            self.edited[("get_linear_spline",json.dumps(base,sort_keys=True))]=("get_linear_spline",base,actual)
            return base
        except Exception:
            self.uncertain=True;raise

    def _create_polygon_mesh(self,args):
        points,faces=args["points"],args["polygons"]
        if any(len(set(face))!=len(face) or max(face)>=len(points) for face in faces):
            raise Rejected("invalid polygon indices")
        parent=self.locate(args["parent_id"]) if args["parent_id"] else None
        previous=list(zip(self.object_order,[o for o,_ in inventory(self.doc)[0]]))
        if len(previous)>=4096:raise Rejected("object limit")
        c4d=self.c4d
        mesh=c4d.PolygonObject(len(points),len(faces))
        if (mesh is None or not isinstance(mesh,c4d.PolygonObject) or mesh.GetDocument() is not None or
            mesh.GetDown() is not None or mesh.GetPointCount()!=len(points) or mesh.GetPolygonCount()!=len(faces)):
            raise Rejected("polygon allocation failed")
        mesh.SetName(args["name"])
        mesh.SetAllPoints([c4d.Vector(*p) for p in points])
        for i,face in enumerate(faces):
            mesh.SetPolygon(i,c4d.CPolygon(*(face if len(face)==4 else face+[face[-1]])))
        mesh.Message(c4d.MSG_UPDATE)
        try:
            self.doc.InsertObject(mesh,parent=parent)
            ident=self.next_object_id;self.next_object_id+=1
            self._refresh_order([*previous,(ident,mesh)])
            base={"object_id":self.oid(ident)}
            actual=self._read("get_mesh",base)
            if (mesh.GetName()!=args["name"] or mesh.GetDocument()!=self.doc or mesh.GetUp()!=parent or
                not close(actual["points"],points) or not close(actual["polygons"],faces)):
                raise RuntimeError("mesh creation readback mismatch")
            self.edited[("get_mesh",json.dumps(base,sort_keys=True))]=("get_mesh",base,actual)
            return base
        except Exception:
            self.uncertain=True;raise

    def _attach_color_bitmap(self,args):
        c4d=self.c4d;material=self.locate(args["material_id"],True)
        if (material.GetType()!=c4d.Mmaterial or material.GetCTracks() or
            material.GetFirstShader() is not None or material[c4d.MATERIAL_COLOR_SHADER] is not None):
            raise Rejected("empty static standard material shader tree required")
        asset=self.assets.get(args["asset"])
        if asset is None or asset[0].is_symlink() or digest(asset[0])!=asset[1]:
            raise Rejected("asset not provisioned or changed")
        if sum(path==asset[0] for path,_ in self.assets.values())!=1:raise Rejected("ambiguous asset token")
        shader=c4d.BaseShader(c4d.Xbitmap)
        if shader is None or shader.GetType()!=c4d.Xbitmap:raise Rejected("bitmap shader allocation failed")
        shader[c4d.BITMAPSHADER_FILENAME]=str(asset[0])
        try:
            material.InsertShader(shader)
            material[c4d.MATERIAL_COLOR_SHADER]=shader
            material[c4d.MATERIAL_USE_COLOR]=True
            material.Message(c4d.MSG_UPDATE)
            base={"material_id":args["material_id"]}
            actual=self._read("get_color_bitmap",base)
            if actual!={"asset":args["asset"],"sha256":asset[1],"enabled":True}:
                raise RuntimeError("bitmap shader link verification failed")
            self.edited[("get_color_bitmap",json.dumps(base,sort_keys=True))]=("get_color_bitmap",base,actual)
            return actual
        except Exception:
            self.uncertain=True;raise

    def _material_structure(self,name,args):
        c4d=self.c4d
        if name=="create_standard_material":
            color=args["color"]
            if any(not 0<=v<=1 for v in color):raise Rejected("color bounds")
            previous=list(self.doc.GetMaterials())
            if len(previous)>=4096:raise Rejected("material limit")
            material=c4d.BaseMaterial(c4d.Mmaterial)
            if material is None or material.GetType()!=c4d.Mmaterial:raise Rejected("standard material allocation failed")
            material.SetName(args["name"])
            material[c4d.MATERIAL_COLOR_COLOR]=c4d.Vector(*color)
            try:
                self.doc.InsertMaterial(material,pred=previous[-1] if previous else None)
                actual=list(self.doc.GetMaterials())
                if actual!=previous+[material]:raise RuntimeError("material insertion order mismatch")
                ident=self.next_material_id;self.next_material_id+=1
                self.material_order.append(ident)
                self.initial_topology=topology(self.doc)
                base={"material_id":self.oid(ident,True)}
                readback=self._read("get_material_color",base)
                if material.GetName()!=args["name"] or not close(readback["value"],color):
                    raise RuntimeError("material creation readback mismatch")
                self.edited[("get_material_color",json.dumps(base,sort_keys=True))]=("get_material_color",base,readback)
                return base
            except Exception:
                self.uncertain=True;raise
        obj=self.locate(args["object_id"])
        material=self.locate(args["material_id"],True)
        reviewed_types={getattr(c4d,s,None) for s in ("Ocube","Osphere","Opolygon")}
        if (obj.GetType() not in reviewed_types and not isinstance(obj,c4d.PolygonObject)) or obj.GetCTracks():
            raise Rejected("reviewed static geometry required")
        if material.GetType()!=c4d.Mmaterial:raise Rejected("standard material required")
        allowed_tags={getattr(c4d,s,None) for s in ("Tphong","Tuvw")}
        if any(tag.GetType() not in allowed_tags for tag in obj.GetTags()):
            raise Rejected("existing texture or unreviewed tag")
        tag=c4d.TextureTag()
        if tag is None or tag.GetType()!=c4d.Ttexture:raise Rejected("texture tag allocation failed")
        tag.SetMaterial(material)
        tag[c4d.TEXTURETAG_RESTRICTION]=""
        try:
            obj.InsertTag(tag)
            self.initial_topology=topology(self.doc)
            base={"object_id":args["object_id"]}
            actual=self._read("get_material_assignment",base)
            if actual!={"material_id":args["material_id"]}:raise RuntimeError("material assignment readback mismatch")
            self.edited[("get_material_assignment",json.dumps(base,sort_keys=True))]=("get_material_assignment",base,actual)
            return actual
        except Exception:
            self.uncertain=True;raise

    def _reviewed_structure(self,name,args):
        previous=list(zip(self.object_order,[o for o,_ in inventory(self.doc)[0]]))
        if name=="create_reviewed_object":
            rule=self.resource_rules.get(args["factory"])
            if rule is None or not callable(rule.get("verify")) or type(rule.get("type")) is not int:
                raise Rejected("unreviewed object factory")
            parent=self.locate(args["parent_id"]) if args["parent_id"] else None
            if len(previous)>=4096: raise Rejected("object limit")
            obj=self.c4d.BaseObject(rule["type"])
            if obj is None or obj.GetType()!=rule["type"] or obj.GetDown() is not None:
                raise Rejected("factory did not allocate a detached leaf")
            try:
                obj.SetName(args["name"]); self.doc.InsertObject(obj,parent=parent)
                new=self.next_object_id; self.next_object_id+=1
                self._refresh_order([*previous,(new,obj)])
                if obj.GetUp()!=parent or not rule["verify"](self.doc,obj): raise RuntimeError("factory postcondition failed")
                return {"object_id":self.oid(new)}
            except Exception:
                self.uncertain=True; raise
        obj=self.locate(args["object_id"])
        branch=self._branch(obj)
        ids=[i for i,o in previous if any(o==n for n in branch)]
        if len(ids)!=len(branch): raise RuntimeError("subtree identity mismatch")
        policy=self.resource_rules.get("subtree")
        if not policy or not callable(policy.get("preflight")) or not callable(policy.get("verify")):
            raise Rejected("reviewed subtree reference policy required")
        # Policy must inventory links, including plugin-owned links it claims
        # to understand. Absence of such policy never authorizes deletion.
        before=policy["preflight"](self.doc,branch,name)
        if before is None: raise Rejected("subtree reference policy rejected operation")
        if name=="delete_subtree":
            if len(branch)!=args["expected_count"]:raise Rejected("subtree count mismatch")
            from host.cinema4d.sdk_links import guard_delete
            guard_delete(self,{self.oid(i) for i in ids})
        if name=="duplicate_subtree" and len(previous)+len(branch)>4096: raise Rejected("object limit")
        try:
            if name=="duplicate_subtree":
                translator=self.c4d.AliasTrans()
                if not translator.Init(self.doc): raise RuntimeError("alias translator initialization failed")
                clone=obj.GetClone(self.c4d.COPYFLAGS_NONE,translator)
                if clone is None: raise RuntimeError("subtree clone failed")
                translator.Translate(True)
                copies=self._branch(clone)
                if len(copies)!=len(branch) or any(a.GetType()!=b.GetType() for a,b in zip(branch,copies)):
                    raise RuntimeError("cloned branch shape mismatch")
                clone.SetName(args["name"])
                self.doc.InsertObject(clone,parent=obj.GetUp(),pred=obj)
                new=list(range(self.next_object_id,self.next_object_id+len(copies)))
                self.next_object_id+=len(copies)
                self._refresh_order([*previous,*zip(new,copies)])
                if not policy["verify"](self.doc,before,branch,copies,name): raise RuntimeError("clone reference verification failed")
                return {"object_id":self.oid(new[0]),"object_ids":[self.oid(i) for i in new]}
            obj.Remove()
            self._refresh_order([(i,o) for i,o in previous if i not in ids])
            if not policy["verify"](self.doc,before,branch,[],name): raise RuntimeError("deletion reference verification failed")
            removed={self.oid(i) for i in ids}
            for key,record in list(self.edited.items()):
                if record[1].get("object_id") in removed: del self.edited[key]
            return {"deleted_count":len(ids)}
        except Exception:
            self.uncertain=True; raise

    def _structure(self,name,args):
        obj=self.locate(args["object_id"])
        previous=list(zip(self.object_order,[o for o,_ in inventory(self.doc)[0]]))
        ident=int(args["object_id"].split(":")[-1])
        if obj.GetCTracks(): raise Rejected("animated hierarchy edits are not reviewed")
        if name=="reparent_object":
            parent=self.locate(args["parent_id"]) if args["parent_id"] else None
            current=parent
            while current is not None:
                if current==obj: raise Rejected("hierarchy cycle")
                current=current.GetUp()
            # Reject animation anywhere inside the moving branch.
            def animated(node):
                if node.GetCTracks(): return True
                child=node.GetDown()
                while child is not None:
                    if animated(child): return True
                    child=child.GetNext()
                return False
            if animated(obj): raise Rejected("animated branch")
            world=obj.GetMg()
            before=matrix(world)
            def mutate():
                obj.Remove()
                self.doc.InsertObject(obj,parent=parent)
                obj.SetMg(world)
                self._refresh_order(previous)
                if obj.GetUp()!=parent or not close(list(matrix(obj.GetMg())),list(before)):
                    raise RuntimeError("reparent readback mismatch")
                # Local transforms legitimately change on reparent.
                for key,record in list(self.edited.items()):
                    if record[0]=="get_transform" and record[1].get("object_id")==args["object_id"]:
                        del self.edited[key]
                return {"object_id":args["object_id"],"parent_id":args["parent_id"]}
        else:
            if obj.GetDown() is not None or obj.GetTags(): raise Rejected("only static tagless leaves are reviewed for clone/delete")
            if name=="duplicate_object":
                if len(previous)>=4096: raise Rejected("object limit")
                def mutate():
                    clone=obj.GetClone(self.c4d.COPYFLAGS_NONE)
                    if clone is None: raise RuntimeError("clone allocation failed")
                    clone.SetName(args["name"])
                    self.doc.InsertObject(clone,parent=obj.GetUp(),pred=obj)
                    new_id=self.next_object_id; self.next_object_id+=1
                    self._refresh_order([*previous,(new_id,clone)])
                    if clone.GetName()!=args["name"] or clone.GetType()!=obj.GetType() or not close(list(matrix(clone.GetMg())),list(matrix(obj.GetMg()))):
                        raise RuntimeError("clone readback mismatch")
                    return {"object_id":self.oid(new_id)}
            else:
                # Explicit deletion only. Unknown plugin references can be affected;
                # the whole-document snapshot remains available for rollback.
                from host.cinema4d.sdk_links import guard_delete
                guard_delete(self,{args["object_id"]})
                def mutate():
                    obj.Remove()
                    self._refresh_order([(i,o) for i,o in previous if i!=ident])
                    for key,record in list(self.edited.items()):
                        if record[1].get("object_id")==args["object_id"]: del self.edited[key]
                    return {"object_id":args["object_id"],"deleted":True}
        try: return mutate()
        except Exception:
            self.uncertain=True; raise

    def _property_entries(self,obj):
        try:return description_rows(self.c4d,obj)
        except ValueError as exc:raise Rejected(str(exc)) from exc

    def _property_token(self,obj,token,write):
        receiver=obj.GetType()
        matches=[(bc,descid,path,unique) for bc,descid,path,unique in self._property_entries(obj)
                 if property_id(receiver,path)==token]
        if len(matches)!=1 or not matches[0][3]:raise Rejected("unknown or ambiguous SDK property identity")
        bc,descid,path,_=matches[0]
        names=reviewed_names(self.rules,receiver,path)
        if len(names)>1:raise Rejected("ambiguous reviewed property policy")
        if names:
            rule,resolved=self._parameter(obj,names[0],write)
            exact=tuple((resolved[i].id,resolved[i].dtype,resolved[i].creator) for i in range(resolved.GetDepth()))
            if exact!=path:raise Rejected("SDK property path changed")
            return names[0],rule,resolved
        if write:raise Rejected("discovered SDK property is not reviewed for writes")
        rule=direct_read_rule(self.c4d,receiver,path,self.description_read_types)
        if rule is None:raise Rejected("SDK property read not authorized")
        return None,rule,descid

    def _parameter(self,obj,name,write):
        if name.startswith(PROPERTY_PREFIX):
            _,rule,descid=self._property_token(obj,name,write)
            return rule,descid
        rule=self.rules.get(name)
        if rule is None or obj.GetType()!=rule["type"]: raise Rejected("parameter not reviewed for receiver")
        path=rule["path"]
        if not 1<=len(path)<=16: raise Rejected("invalid reviewed path")
        matches=[]
        description=obj.GetDescription(self.c4d.DESCFLAGS_DESC_NONE)
        for index,(bc,descid,_) in enumerate(description):
            if index>=4096: raise Rejected("description limit")
            if descid.GetDepth()!=len(path): continue
            if all(descid[i].id==n and descid[i].dtype==t and (creator==-1 or descid[i].creator==creator)
                   for i,(n,t,creator) in enumerate(path)):
                if bc is not None and not bc.GetBool(self.c4d.DESC_HIDE):
                    matches.append((bc,descid))
        # Implicit vector components may not have a standalone browse row.
        # Only complete a locally reviewed exact path; never accept caller IDs.
        if not matches and len(path)>1:
            requested=self.c4d.DescID(*(self.c4d.DescLevel(n,t,0 if creator==-1 else creator) for n,t,creator in path))
            complete=description.CheckDescID(requested,[obj])
            if complete is not None and complete.GetDepth()==len(path) and all(
                complete[i].id==n and complete[i].dtype==t and (creator==-1 or complete[i].creator==creator)
                for i,(n,t,creator) in enumerate(path)):
                bc=description.GetParameter(complete)
                if bc is not None and not bc.GetBool(self.c4d.DESC_HIDE): matches.append((bc,complete))
        if len(matches)!=1: raise Rejected("missing or ambiguous reviewed parameter")
        bc,descid=matches[0]
        if write and (bc.GetBool(self.c4d.DESC_READONLY) or not obj.GetEnabling(descid)):
            raise Rejected("parameter not editable")
        return rule,descid

    def _param_value(self,rule,value,*,write=False):
        codec=rule["codec"]
        if codec=="Vector":
            values=validate_value(value,VECTOR) if write else vec(value)
            if any(not math.isfinite(v) for v in values):raise Rejected("invalid native vector")
            if write and any(not rule["minimum"]<=x<=rule["maximum"] for x in values): raise Rejected("parameter bounds")
            return values
        if codec=="Bool":
            if type(value) is not bool and (write or type(value) is not int or value not in (0,1)): raise Rejected("invalid native Boolean")
            return bool(value)
        if codec in ("Float","Int32"):
            if type(value) not in ((int,) if codec=="Int32" else (int,float)) or not math.isfinite(value): raise Rejected("invalid native scalar")
            if write and not rule["minimum"]<=value<=rule["maximum"]: raise Rejected("parameter bounds")
            if write and "choices" in rule and value not in rule["choices"].values():
                raise Rejected("unreviewed enum choice")
            return value
        if codec=="String": return validate_value(value,{"type":"string","maxLength":4096})
        raise Rejected("unsupported parameter codec")

    def _animation_parameter(self,obj,name,write):
        c4d=self.c4d
        # The built-in relative-position vector channels are the initial
        # reviewed vector animation family. Rotation needs synchronized keys.
        channel,_,axis_name=name.partition(".")
        if channel in ("position","rotation","scale") and axis_name in ("x","y","z"):
            axis={"x":c4d.VECTOR_X,"y":c4d.VECTOR_Y,"z":c4d.VECTOR_Z}[axis_name]
            symbol={"position":"ID_BASEOBJECT_REL_POSITION","rotation":"ID_BASEOBJECT_REL_ROTATION","scale":"ID_BASEOBJECT_REL_SCALE"}[channel]
            parameter=getattr(c4d,symbol)
            description=obj.GetDescription(c4d.DESCFLAGS_DESC_NONE)
            partial=c4d.DescID(c4d.DescLevel(parameter,c4d.DTYPE_VECTOR,0),
                               c4d.DescLevel(axis,c4d.DTYPE_REAL,0))
            descid=description.CheckDescID(partial,[obj])
            if descid is None or descid.GetDepth()!=2 or descid[0].id!=parameter or descid[0].dtype!=c4d.DTYPE_VECTOR or descid[1].id!=axis or descid[1].dtype!=c4d.DTYPE_REAL:
                raise Rejected("position component unavailable")
            if write and not obj.GetEnabling(descid): raise Rejected("position component not editable")
            return {"codec":"Float","minimum":1e-6 if channel=="scale" else -1e9,"maximum":1e6 if channel=="scale" else 1e9},descid
        return self._parameter(obj,name,write)
    def _key(self,obj,args,doc,write):
        c4d=self.c4d
        rule,descid=self._animation_parameter(obj,args["parameter"],write)
        if rule["codec"]!="Float": raise Rejected("only reviewed floating-point value tracks")
        track=obj.FindCTrack(descid)
        if track is None or track.GetTrackCategory()!=c4d.CTRACK_CATEGORY_VALUE: raise Rejected("no reviewed value track")
        curve=track.GetCurve()
        if curve is None: raise Rejected("missing curve")
        fps=doc.GetFps()
        if not 1<=fps<=1000: raise Rejected("unsupported document FPS")
        found=curve.FindKey(c4d.BaseTime(args["frame"],fps))
        if not found or found["key"].GetTime()!=c4d.BaseTime(args["frame"],fps): raise Rejected("exact existing key required")
        return rule,curve,found["key"]

    def _read(self,name,args,doc=None):
        doc=self.doc if doc is None else doc
        if name=="_native_call_state":
            from host.cinema4d.native_call_family import observe
            return observe(self,args,doc)
        if name=="_native_reader_value":
            from host.cinema4d.sdk_methods import invoke
            return invoke(self,args.get("material_id",args.get("object_id")),args["reader_id"],args["arguments"],doc=doc)
        if name=="get_skin_weights":
            from host.cinema4d.skin_weights import read
            return read(self,args,doc)
        if name=="get_resource_links":
            from host.cinema4d.sdk_links import read
            return read(self,args,doc)
        if name=="get_attached_resources":
            from host.cinema4d.attached_resources import read
            return read(self,args,doc)
        if name=="discover_native_resources":
            if doc is not self.doc:raise Rejected("nested leases are live only")
            return self.resource_leases.list(args["owner_id"],args["offset"],args["limit"])
        if name=="discover_sdk_methods":
            from host.cinema4d.sdk_methods import discover
            return discover(self,args["receiver_id"])
        if name=="inventory": return self.describe()
        if name=="search_scene":
            rows=self.describe()["objects"]
            query=args["query"].casefold()
            matches=[row for row in rows if query in row["name"].casefold() or query==str(row["type"])]
            offset,limit=args["offset"],args["limit"]
            return {"total":len(matches),"objects":matches[offset:offset+limit],
                    "next_offset":offset+limit if offset+limit<len(matches) else None}
        if name=="inspect_resource_relationships":
            from host.cinema4d.resource_observation import inspect_relationships
            return inspect_relationships(self,args["object_id"],args["offset"],args["limit"])
        if name=="evaluate_geometry":
            from host.cinema4d.observation import evaluate_geometry
            return evaluate_geometry(self,args["object_id"],args["frame"])
        if name=="sample_sequential_geometry":
            from host.cinema4d.observation import sample_sequential_geometry
            return sample_sequential_geometry(self,args["object_id"],args["first"],args["last"])
        if name=="sample_evaluated_geometry":
            from host.cinema4d.observation import sample_evaluated_geometry
            return sample_evaluated_geometry(self,args["object_id"],args["frames"])
        if name=="observe_mograph_clones":
            from host.cinema4d.observation import observe_mograph_clones
            return observe_mograph_clones(self,args["object_id"],args["frame"],args["offset"],args["limit"])
        if name=="sample_joint_pose":
            from host.cinema4d.observation import sample_joint_pose
            return sample_joint_pose(self,args["object_id"],args["frames"])
        if name=="inspect_assets":
            return self._inspect_assets(doc)
        if name=="render_frames":
            return self._render_frames(args)
        if name=="render_multipass":
            return self._render_multipass(args)
        if name=="get_render_options":
            c4d=self.c4d
            rd=doc.GetActiveRenderData()
            if rd is None: raise Rejected("no active render settings")
            return {"engine":int(rd[c4d.RDATA_RENDERENGINE]),"multipass":bool(rd[c4d.RDATA_MULTIPASS_ENABLE]),
                    "first":rd[c4d.RDATA_FRAMEFROM].GetFrame(doc.GetFps()),"last":rd[c4d.RDATA_FRAMETO].GetFrame(doc.GetFps())}
        if name=="get_render_settings":
            rd=doc.GetActiveRenderData()
            if rd is None: raise Rejected("no active render settings")
            return {"width":int(rd[self.c4d.RDATA_XRES]),"height":int(rd[self.c4d.RDATA_YRES]),"renderer":int(rd[self.c4d.RDATA_RENDERENGINE])}
        material="material_id" in args
        obj=self.locate(args["material_id"] if material else args["object_id"],material,doc)
        c4d=self.c4d
        if name=="get_transform": return {"position":vec(obj.GetRelPos()),"rotation":vec(obj.GetRelRot()),"scale":vec(obj.GetRelScale())}
        if name=="get_name": return {"name":obj.GetName()}
        if name=="get_linear_spline":
            if (not isinstance(obj,c4d.SplineObject) or obj.GetInterpolationType()!=c4d.SPLINETYPE_LINEAR or
                obj.GetSegmentCount()!=0 or not 2<=obj.GetPointCount()<=4096):
                raise Rejected("bounded implicit single-segment linear spline required")
            points=[vec(p) for p in obj.GetAllPoints()]
            if len(points)!=obj.GetPointCount() or any(not math.isfinite(v) for p in points for v in p):
                raise RuntimeError("invalid spline points")
            return {"points":points,"closed":bool(obj.IsClosed())}
        if name=="get_geometry":
            if not isinstance(obj,c4d.PointObject): raise Rejected("not an editable point object")
            points=obj.GetPointCount()
            polygons=obj.GetPolygonCount() if isinstance(obj,c4d.PolygonObject) else 0
            if not 0<=points<=MAX_GEOMETRY or not 0<=polygons<=MAX_GEOMETRY: raise Rejected("geometry exceeds limits")
            return {"points":points,"polygons":polygons}
        if name in ("get_point","get_polygon"):
            geometry=self._read("get_geometry",args,doc)
            i=args["index"]
            if name=="get_point":
                if i>=geometry["points"]: raise Rejected("point index")
                return {"value":vec(obj.GetPoint(i))}
            if i>=geometry["polygons"]: raise Rejected("polygon index")
            p=obj.GetPolygon(i)
            return {"indices":[p.a,p.b,p.c] if p.c==p.d else [p.a,p.b,p.c,p.d]}
        if name=="get_mesh":
            geometry=self._read("get_geometry",args,doc)
            if not isinstance(obj,c4d.PolygonObject) or max(geometry.values())>4096: raise Rejected("bounded polygon mesh required")
            return {"points":[vec(v) for v in obj.GetAllPoints()],
                    "polygons":[[p.a,p.b,p.c] if p.c==p.d else [p.a,p.b,p.c,p.d] for p in obj.GetAllPolygons()]}
        if name=="get_ngons":
            if not isinstance(obj,c4d.PolygonObject) or obj.GetPolygonCount()>4096: raise Rejected("bounded polygon mesh required")
            count,mapping=obj.GetPolygonTranslationMap()
            if len(mapping)!=obj.GetPolygonCount(): raise RuntimeError("invalid n-gon map")
            return {"group_count":count,"polygon_groups":list(mapping),"ngon_count":obj.GetNgonCount()}
        if name=="get_uv":
            tag=self._uv(obj,args["index"])
            data=tag.GetSlow(args["index"])
            return {"corners":[vec(data[k]) for k in ("a","b","c","d")]}
        if name=="inspect_description":
            rows=[];receiver=obj.GetType()
            for bc,descid,path,unique in self._property_entries(obj):
                token=property_id(receiver,path)
                names=reviewed_names(self.rules,receiver,path)
                direct=direct_read_rule(c4d,receiver,path,self.description_read_types)
                readable=writable=False;codec=None
                if unique and len(names)<=1:
                    if names:
                        try:
                            rule,resolved=self._parameter(obj,names[0],False)
                            exact=tuple((resolved[i].id,resolved[i].dtype,resolved[i].creator) for i in range(resolved.GetDepth()))
                            readable=exact==path;codec=rule["codec"]
                            if readable and not obj.GetCTracks():
                                self._parameter(obj,names[0],True);writable=True
                        except Rejected:pass
                    elif direct is not None:readable=True;codec=direct["codec"]
                from host.cinema4d.sdk_links import rule as link_rule
                link=link_rule(c4d,obj,token,path) if unique else None
                rows.append({"path":[list(level) for level in path],"property_id":token,
                    "link_property":link[0] if link else None,
                    "name":bc.GetString(c4d.DESC_NAME),"readonly":bc.GetBool(c4d.DESC_READONLY),
                    "readable":readable,"writable":writable,"codec":codec,"reviewed_parameter":names[0] if len(names)==1 else None})
            return {"parameters":rows,"receiver_type":receiver,"direct_read_policy":receiver in self.description_read_types}
        if name=="inspect_shaders":
            return {"shaders":[row for _,row in self._shaders(obj)]}
        if name=="get_color_bitmap":
            if obj.GetType()!=c4d.Mmaterial:raise Rejected("standard material required")
            shader=obj[c4d.MATERIAL_COLOR_SHADER]
            enabled=bool(obj[c4d.MATERIAL_USE_COLOR])
            if shader is None:return {"asset":"","sha256":"","enabled":enabled}
            if shader.GetType()!=c4d.Xbitmap or not any(node==shader for node,_ in self._shaders(obj)):
                raise Rejected("reviewed owned bitmap shader required")
            path=Path(str(shader[c4d.BITMAPSHADER_FILENAME]))
            matches=[(token,sha) for token,(asset,sha) in self.assets.items() if path.is_absolute() and path.resolve()==asset]
            if len(matches)!=1 or not path.is_file() or path.is_symlink() or digest(path)!=matches[0][1]:
                raise Rejected("unprovisioned or changed bitmap asset")
            return {"asset":matches[0][0],"sha256":matches[0][1],"enabled":enabled}
        if name=="get_bitmap_asset":
            shader=self._bitmap(obj,args["shader"])
            return {"value":str(shader[c4d.BITMAPSHADER_FILENAME])}
        if name=="inspect_node_material":
            import maxon
            rows=[]
            nm=obj.GetNodeMaterialReference()
            for space in ("net.maxon.nodespace.standard","com.redshift3d.redshift4c4d.class.nodespace"):
                if not nm.HasSpace(space): continue
                graph=nm.GetGraph(space)
                if graph.IsNullValue(): raise RuntimeError("malformed material graph")
                for node in graph.GetViewRoot().GetInnerNodes(mask=maxon.NODE_KIND.NODE,includeThis=False):
                    if len(rows)>=4096: raise Rejected("node inventory limit")
                    rows.append({"space":space,"path":str(node.GetPath()),"id":str(node.GetId())})
            return {"nodes":rows}
        if name=="get_reviewed_graph":
            graph,_=self._reviewed_graph(obj,args["graph"])
            return self._graph_state(graph)
        if name=="get_node_port":
            _,port,rule=self._node_port(obj,args["port"])
            value=port.GetPortValue()
            if type(value) not in (int,float) or not math.isfinite(value): raise Rejected("not a numeric node port")
            return {"value":value}
        if name=="get_material_assignment":
            tags=[tag for tag in obj.GetTags() if tag.GetType()==c4d.Ttexture]
            if not tags:return {"material_id":""}
            if len(tags)!=1 or tags[0][c4d.TEXTURETAG_RESTRICTION]:
                raise Rejected("ambiguous or restricted material assignment")
            linked=tags[0].GetMaterial()
            matches=[i for i,material in zip(self.material_order,doc.GetMaterials()) if material==linked] if linked is not None else []
            if len(matches)!=1:raise Rejected("unresolved material assignment")
            return {"material_id":self.oid(matches[0],True)}
        if name=="get_material_color":
            if obj.GetType()!=c4d.Mmaterial: raise Rejected("not a standard material")
            return {"value":vec(obj[c4d.MATERIAL_COLOR_COLOR])}
        if name=="discover_parameters":
            found=[]
            for key in sorted(self.rules):
                try: rule,descid=self._parameter(obj,key,False)
                except Rejected: continue
                try: self._parameter(obj,key,True); writable=not bool(obj.GetCTracks())
                except Rejected: writable=False
                path=tuple((descid[i].id,descid[i].dtype,descid[i].creator) for i in range(descid.GetDepth()))
                item={"parameter":key,"property_id":property_id(obj.GetType(),path),"codec":rule["codec"],"writable":writable}
                if "choices" in rule:item["choices"]=rule["choices"]
                if rule["codec"] in ("Float","Int32","Vector"):
                    item.update(minimum=rule["minimum"],maximum=rule["maximum"])
                found.append(item)
            return {"parameters":found,"by_name":{item["parameter"]:item["property_id"] for item in found}}
        if name=="get_parameter":
            rule,descid=self._parameter(obj,args["parameter"],False)
            return {"value":self._param_value(rule,obj.GetParameter(descid,c4d.DESCFLAGS_GET_NONE))}
        if name=="get_keyframe_tangents":
            rule,curve,key=self._key(obj,args,doc,False)
            return {"left_time":key.GetTimeLeft().Get(),"right_time":key.GetTimeRight().Get(),
                    "left_value":key.GetValueLeft(),"right_value":key.GetValueRight()}
        if name in ("get_keyframe","get_keyframe_interpolation"):
            rule,curve,key=self._key(obj,args,doc,False)
            result={"value":self._param_value(rule,key.GetValue())}
            if name=="get_keyframe_interpolation":
                result["interpolation"]=next((n for n,v in self._interpolations().items() if key.GetInterpolation()==v),"unknown")
            return result
        raise Rejected("unknown read")

    def _shaders(self,material):
        rows=[]
        def visit(shader,parent,depth):
            if depth>32: raise Rejected("shader hierarchy depth")
            while shader is not None:
                if len(rows)>=4096: raise Rejected("shader inventory limit")
                ident=len(rows)+1
                row={"id":ident,"parent":parent,"type":shader.GetType(),"name":shader.GetName()}
                if shader.GetType()==self.c4d.Xbitmap:
                    row["bitmap_name"]=Path(str(shader[self.c4d.BITMAPSHADER_FILENAME])).name
                rows.append((shader,row))
                visit(shader.GetDown(),ident,depth+1)
                shader=shader.GetNext()
        visit(material.GetFirstShader(),0,0)
        return rows
    def _bitmap(self,material,index):
        rows=self._shaders(material)
        if not 1<=index<=len(rows) or rows[index-1][0].GetType()!=self.c4d.Xbitmap: raise Rejected("bitmap shader required")
        return rows[index-1][0]
    def _node_port(self,material,token):
        import maxon
        rule=self.node_rules.get(token)
        if rule is None or material.GetType()!=rule["material_type"]: raise Rejected("unreviewed node port")
        nm=material.GetNodeMaterialReference()
        if not nm.HasSpace(rule["space"]): raise Rejected("node space unavailable")
        graph=nm.GetGraph(rule["space"])
        if graph.IsNullValue(): raise Rejected("empty node graph")
        node=graph.GetNode(maxon.NodePath(rule["node_path"]))
        if not node.IsValid() or str(node.GetId())!=rule["node_id"]: raise Rejected("node identity mismatch")
        port=node.GetInputs().FindChild(rule["port_id"])
        if not port.IsValid(): raise Rejected("port unavailable")
        return graph,port,rule
    def _reviewed_graph(self,material,token):
        rule=self.node_rules.get(token)
        if rule is None or material.GetType()!=rule.get("material_type") or "recipes" not in rule:
            raise Rejected("unreviewed graph space")
        nm=material.GetNodeMaterialReference()
        if not nm.HasSpace(rule["space"]): raise Rejected("missing node space")
        graph=nm.GetGraph(rule["space"])
        if graph.IsNullValue(): raise Rejected("empty graph")
        return graph,rule

    def _graph_state(self,graph):
        import maxon
        root=graph.GetViewRoot()
        nodes=[]; edges=[]
        for node in root.GetInnerNodes(mask=maxon.NODE_KIND.NODE,includeThis=False):
            if len(nodes)>=4096: raise Rejected("graph node budget")
            nodes.append([str(node.GetPath()),str(node.GetValue("net.maxon.node.attribute.assetid")[0])])
        for port in root.GetInnerNodes(mask=maxon.NODE_KIND.OUTPORT,includeThis=False):
            for target,wires in port.GetConnections(maxon.PORT_DIR.OUTPUT):
                if len(edges)>=16384: raise Rejected("graph edge budget")
                edges.append([str(port.GetPath()),str(target.GetPath())])
        return {"nodes":sorted(nodes),"edges":sorted(edges)}

    def _edit_graph(self,args,*,dynamic=False):
        import maxon
        material=self.locate(args["material_id"],True)
        graph,rule=self._reviewed_graph(material,args["graph"])
        before=self._graph_state(graph)
        if dynamic:
            from host.cinema4d.graph_plan import compile_plan
            recipe=compile_plan(rule,before,args["steps"])
        else:recipe=rule["recipes"].get(args["recipe"])
        if not isinstance(recipe,dict) or not 1<=len(recipe.get("steps",[]))<=32:
            raise Rejected("unreviewed graph recipe")
        if before!=recipe["before"]: raise Rejected("graph precondition mismatch")
        base={k:args[k] for k in ("material_id","graph")}
        record_key=("get_reviewed_graph",json.dumps(base,sort_keys=True))
        if record_key not in self.before_edits and int(args["material_id"].split(":m")[-1]) in self.transaction[7]:
            original,_=load_external(self.c4d,self.transaction[1])
            saved_order,saved_topology,saved_materials=self.object_order,self.initial_topology,self.material_order
            try:
                self.object_order,self.initial_topology,self.material_order=self.transaction[5:8]
                self.before_edits[record_key]=("get_reviewed_graph",base,self._read("get_reviewed_graph",base,original))
            finally: self.object_order,self.initial_topology,self.material_order=saved_order,saved_topology,saved_materials
        try:
            with graph.BeginTransaction() as transaction:
                for step in recipe["steps"]:
                    op=step["op"]
                    if op=="add":
                        node=graph.AddChild(maxon.Id(step["id"]),maxon.Id(step["asset"]))
                        if not node.IsValid(): raise RuntimeError("node creation failed")
                    elif op=="remove":
                        node=graph.GetNode(maxon.NodePath(step["path"]))
                        if not node.IsValid() or node.IsRoot(): raise RuntimeError("node deletion target")
                        node.Remove()
                    elif op in ("connect","replace_input"):
                        src=graph.GetNode(maxon.NodePath(step["source"]))
                        dst=graph.GetNode(maxon.NodePath(step["target"]))
                        if not src.IsValid() or not dst.IsValid() or src.GetKind()!=maxon.NODE_KIND.OUTPORT or dst.GetKind()!=maxon.NODE_KIND.INPORT:
                            raise RuntimeError("graph port identity mismatch")
                        if op=="replace_input": dst.RemoveConnections(maxon.PORT_DIR.INPUT,maxon.Wires.All())
                        if not src.IsConnectable(dst): raise RuntimeError("incompatible graph connection")
                        src.Connect(dst)
                    else: raise RuntimeError("invalid installed graph recipe")
                if self._graph_state(graph)!=recipe["after"]: raise RuntimeError("graph topology verification failed")
                transaction.Commit()
            base={k:args[k] for k in ("material_id","graph")}
            actual=self._read("get_reviewed_graph",base)
            if actual!=recipe["after"]: raise RuntimeError("committed graph readback mismatch")
            self.edited[("get_reviewed_graph",json.dumps(base,sort_keys=True))]=("get_reviewed_graph",base,actual)
            # Numeric port expectations may no longer exist after graph edits.
            for key,record in list(self.edited.items()):
                if record[0]=="get_node_port" and record[1]["material_id"]==args["material_id"]:
                    self.edited.pop(key)
            return actual
        except Exception:
            self.uncertain=True; raise

    def _asset_rows(self,doc):
        c4d=self.c4d
        rows=[]
        flags=c4d.ASSETDATA_FLAG_NODOCUMENT|c4d.ASSETDATA_FLAG_COLLECT_NODES_ASSETS
        status=c4d.documents.GetAllAssetsNew(doc,False,"",flags,rows)
        if status not in (c4d.GETALLASSETSRESULT_OK,c4d.GETALLASSETSRESULT_MISSING) or len(rows)>4096: raise Rejected("asset inventory unavailable or exceeds limit")
        return status,rows

    def _isolated_assets(self,doc,target):
        # Refuse repository URLs, external absolute paths and ambiguous
        # basename-only resolution. SDK existence alone is not isolation.
        status,rows=self._asset_rows(doc)
        if status!=self.c4d.GETALLASSETSRESULT_OK: raise RuntimeError("packaged assets missing")
        root=target.resolve()
        for row in rows:
            name=str(row.get("filename",""))
            path=Path(name)
            if not name or "://" in name or not path.is_absolute() or not row.get("exists"):
                raise RuntimeError("unproven packaged asset location")
            real=path.resolve(strict=True)
            if not real.is_relative_to(root) or not real.is_file(): raise RuntimeError("asset escapes package")
        return len(rows)

    def _inspect_assets(self,doc):
        c4d=self.c4d
        status,rows=self._asset_rows(doc)
        return {"complete":status==c4d.GETALLASSETSRESULT_OK,"assets":[{"name":Path(str(r.get("filename",""))).name,"exists":bool(r.get("exists"))} for r in rows]}

    def _interpolations(self):
        c4d=self.c4d
        return {"linear":c4d.CINTERPOLATION_LINEAR,"step":c4d.CINTERPOLATION_STEP,"spline":c4d.CINTERPOLATION_SPLINE}
    def _uv(self,obj,index):
        if not isinstance(obj,self.c4d.PolygonObject) or not 0<=index<obj.GetPolygonCount(): raise Rejected("polygon index")
        tags=[t for t in obj.GetTags() if t.GetType()==self.c4d.Tuvw]
        if len(tags)!=1 or tags[0].GetDataCount()!=obj.GetPolygonCount(): raise Rejected("one matching UVW tag required")
        return tags[0]

    def _prepare_write(self,name,args):
        if name=="set_render_options":
            c4d=self.c4d
            if args["first"]>args["last"]: raise Rejected("invalid render range")
            engine=getattr(c4d,"RDATA_RENDERENGINE_STANDARD" if args["engine"]=="standard" else "VPrsrenderer",None)
            if engine is None: raise Rejected("renderer unavailable")
            if args["engine"]!="standard" and c4d.plugins.FindPlugin(engine,c4d.PLUGINTYPE_VIDEOPOST) is None:
                raise Rejected("renderer not installed")
            rd=self.doc.GetActiveRenderData()
            if args["engine"]!="standard":
                # Do not discard existing video posts or auto-create an
                # unreviewed renderer plugin. Require the existing effect.
                effect=rd.GetFirstVideoPost()
                found=False
                while effect is not None:
                    if effect.GetType()==engine: found=True
                    elif not effect.RenderEngineCheck(engine): raise Rejected("incompatible existing video post")
                    effect=effect.GetNext()
                if not found: raise Rejected("reviewed renderer video post required")
            before=self._read("get_render_options",{})
            desired={**args,"engine":engine}
            def mutate():
                rd[c4d.RDATA_RENDERENGINE]=engine
                rd[c4d.RDATA_MULTIPASS_ENABLE]=args["multipass"]
                rd[c4d.RDATA_FRAMEFROM]=c4d.BaseTime(args["first"],self.doc.GetFps())
                rd[c4d.RDATA_FRAMETO]=c4d.BaseTime(args["last"],self.doc.GetFps())
            return "get_render_options",{},before,desired,mutate
        if name=="set_render_size":
            before=self._read("get_render_settings",{})
            desired={**before,**args}
            rd=self.doc.GetActiveRenderData()
            def mutate():
                rd[self.c4d.RDATA_XRES]=float(args["width"])
                rd[self.c4d.RDATA_YRES]=float(args["height"])
            return "get_render_settings",{},before,desired,mutate
        material="material_id" in args
        obj=self.locate(args["material_id"] if material else args["object_id"],material)
        if name not in ("set_keyframe","set_keyframe_tangents") and obj.GetCTracks(): raise Rejected("animated resource requires a reviewed animation edit")
        c4d=self.c4d
        base={k:v for k,v in args.items() if k in ("object_id","material_id","index","parameter","frame","shader","port")}
        reader={"set_transform":"get_transform",
                "replace_mesh":"get_mesh","set_linear_spline_closed":"get_linear_spline","set_uv":"get_uv","set_node_port":"get_node_port","set_bitmap_asset":"get_bitmap_asset","set_material_color":"get_material_color","set_parameter":"get_parameter","set_keyframe":"get_keyframe","set_keyframe_tangents":"get_keyframe_tangents"}[name]
        before=self._read(reader,base)
        desired={k:v for k,v in args.items() if k not in base}
        if name=="set_transform":
            if any(not 1e-6<=v<=1e6 for v in args["scale"]): raise Rejected("unsupported scale")
            def mutate():
                obj.SetRelPos(c4d.Vector(*args["position"]))
                obj.SetRelRot(c4d.Vector(*args["rotation"]))
                obj.SetRelScale(c4d.Vector(*args["scale"]))
        elif name=="set_linear_spline_closed":
            if obj.GetTags():raise Rejected("tagless spline required")
            if args["closed"] and (len(before["points"])<3 or before["points"][0]==before["points"][-1]):
                raise Rejected("invalid closed spline")
            desired={**before,"closed":args["closed"]}
            def mutate():
                obj[c4d.SPLINEOBJECT_CLOSED]=args["closed"]
                obj.Message(c4d.MSG_UPDATE)
        elif name=="replace_mesh":
            if not isinstance(obj,c4d.PolygonObject) or obj.GetTags() or obj.GetNgonCount(): raise Rejected("resize requires tagless non-n-gon mesh")
            points,faces=args["points"],args["polygons"]
            if any(len(set(face))!=len(face) or max(face)>=len(points) for face in faces): raise Rejected("invalid replacement polygon indices")
            def mutate():
                if not obj.ResizeObject(len(points),len(faces)): raise RuntimeError("mesh resize failed")
                obj.SetAllPoints([c4d.Vector(*v) for v in points])
                for i,face in enumerate(faces): obj.SetPolygon(i,c4d.CPolygon(*(face if len(face)==4 else face+[face[-1]])))
                obj.Message(c4d.MSG_UPDATE)
                # Individual point/polygon readbacks are superseded by the full mesh.
                for key,record in list(self.edited.items()):
                    if record[0] in ("get_point","get_polygon") and record[1].get("object_id")==args["object_id"]: del self.edited[key]
        elif name=="set_uv":
            tag=self._uv(obj,args["index"])
            def mutate(): tag.SetSlow(args["index"],*(c4d.Vector(*v) for v in args["corners"]))
        elif name=="set_node_port":
            graph,port,rule=self._node_port(obj,args["port"])
            value=args["value"]
            if not rule["minimum"]<=value<=rule["maximum"]: raise Rejected("node port bounds")
            desired={"value":value}
            def mutate():
                with graph.BeginTransaction() as transaction:
                    port.SetPortValue(float(value))
                    transaction.Commit()
        elif name=="set_bitmap_asset":
            shader=self._bitmap(obj,args["shader"])
            asset=self.assets.get(args["asset"])
            if asset is None or digest(asset[0])!=asset[1]: raise Rejected("asset not provisioned or changed")
            desired={"value":str(asset[0])}
            def mutate(): shader[c4d.BITMAPSHADER_FILENAME]=desired["value"]
        elif name=="set_material_color":
            if any(not 0<=x<=1 for x in args["value"]): raise Rejected("color bounds")
            def mutate(): obj[c4d.MATERIAL_COLOR_COLOR]=c4d.Vector(*args["value"])
        elif name=="set_keyframe_tangents":
            _,curve,key=self._key(obj,args,self.doc,True)
            if key.GetInterpolation()!=c4d.CINTERPOLATION_SPLINE: raise Rejected("spline key required")
            def mutate():
                key.SetTimeLeft(curve,c4d.BaseTime(args["left_time"]))
                key.SetTimeRight(curve,c4d.BaseTime(args["right_time"]))
                key.SetValueLeft(curve,args["left_value"])
                key.SetValueRight(curve,args["right_value"])
        elif name=="set_keyframe":
            rule,curve,key=self._key(obj,args,self.doc,True)
            value=self._param_value(rule,args["value"],write=True)
            desired={"value":value}
            def mutate(): key.SetValue(curve,value)
        else:
            rule,descid=self._parameter(obj,args["parameter"],True)
            value=self._param_value(rule,args["value"],write=True)
            desired={"value":value}
            native=c4d.Vector(*value) if rule["codec"]=="Vector" else value
            def mutate():
                if not obj.SetParameter(descid,native,c4d.DESCFLAGS_SET_NONE): raise RuntimeError("SDK parameter write failed")
        return reader,base,before,desired,mutate

    def _upsert_key(self,args):
        obj=self.locate(args["object_id"])
        c4d=self.c4d
        rule,descid=self._animation_parameter(obj,args["parameter"],True)
        if rule["codec"]!="Float": raise Rejected("only reviewed scalar value tracks")
        value=self._param_value(rule,args["value"],write=True)
        inter=self._interpolations()[args["interpolation"]]
        fps=self.doc.GetFps()
        if not 1<=fps<=1000: raise Rejected("invalid FPS")
        track=obj.FindCTrack(descid)
        if track is not None and track.GetTrackCategory()!=c4d.CTRACK_CATEGORY_VALUE: raise Rejected("not a value track")
        base={k:args[k] for k in ("object_id","parameter","frame")}
        try:
            if track is None:
                track=c4d.CTrack(obj,descid)
                if track is None: raise RuntimeError("track allocation failed")
                obj.InsertTrackSorted(track)
            curve=track.GetCurve()
            time=c4d.BaseTime(args["frame"],fps)
            found=curve.FindKey(time)
            if not found or found["key"].GetTime()!=time: found=curve.AddKey(time)
            if not found: raise RuntimeError("key allocation failed")
            key=found["key"]; key.SetValue(curve,value); key.SetInterpolation(curve,inter)
            self.initial_topology=topology(self.doc)
            actual=self._read("get_keyframe_interpolation",base)
            if not close(actual["value"],value) or actual["interpolation"]!=args["interpolation"]: raise RuntimeError("key readback mismatch")
            self.edited[("get_keyframe_interpolation",json.dumps(base,sort_keys=True))]=("get_keyframe_interpolation",base,actual)
            old=("get_keyframe",json.dumps(base,sort_keys=True))
            self.edited.pop(old,None)
            return actual
        except Exception:
            self.uncertain=True; raise

    def _triangulate_uv(self,args):
        obj=self.locate(args["object_id"])
        c4d=self.c4d
        mesh=self._read("get_mesh",args)
        if obj.GetCTracks() or obj.GetNgonCount() or len(obj.GetTags())!=1: raise Rejected("single UVW tag, static non-n-gon mesh required")
        tag=self._uv(obj,0)
        faces=[]; uvs=[]
        for i,face in enumerate(mesh["polygons"]):
            old=self._read("get_uv",{**args,"index":i})["corners"]
            if len(face)==3: faces.append(face); uvs.append(old)
            else:
                faces.extend((face[:3],[face[0],face[2],face[3]]))
                uvs.extend(([old[0],old[1],old[2],old[2]],[old[0],old[2],old[3],old[3]]))
        if len(faces)>4096: raise Rejected("triangulation budget")
        if not callable(getattr(c4d,"UVWTag",None)): raise Rejected("UVW allocation unavailable")
        new_tag=c4d.UVWTag(len(faces))
        if new_tag is None: raise Rejected("UVW allocation failed")
        new_tag.SetName(tag.GetName())
        try:
            tag.Remove()
            if not obj.ResizeObject(len(mesh["points"]),len(faces)): raise RuntimeError("resize failed")
            obj.SetAllPoints([c4d.Vector(*v) for v in mesh["points"]])
            for i,face in enumerate(faces):
                obj.SetPolygon(i,c4d.CPolygon(*face,face[-1]))
                new_tag.SetSlow(i,*(c4d.Vector(*v) for v in uvs[i]))
            obj.InsertTag(new_tag); obj.Message(c4d.MSG_UPDATE)
            self.initial_topology=topology(self.doc)
            for key,record in list(self.edited.items()):
                if record[1].get("object_id")==args["object_id"] and record[0] in ("get_mesh","get_point","get_polygon","get_uv"): del self.edited[key]
            actual=self._read("get_mesh",args)
            if not close(actual["polygons"],faces) or not close(actual["points"],mesh["points"]): raise RuntimeError("mesh readback mismatch")
            self.edited[("get_mesh",json.dumps(args,sort_keys=True))]=("get_mesh",args,actual)
            for i,wanted in enumerate(uvs):
                base={**args,"index":i}
                result=self._read("get_uv",base)
                if not close(result["corners"],wanted): raise RuntimeError("UVW remap mismatch")
                self.edited[("get_uv",json.dumps(base,sort_keys=True))]=("get_uv",base,result)
            return actual
        except Exception:
            self.uncertain=True; raise

    def _vector_key(self,args):
        obj=self.locate(args["object_id"])
        members=[{"object_id":args["object_id"],"parameter":args["channel"]+"."+axis,
                  "frame":args["frame"],"value":value,"interpolation":args["interpolation"]}
                 for axis,value in zip("xyz",args["value"])]
        # Preflight all three channels before the first key mutation.
        for member in members:
            rule,descid=self._animation_parameter(obj,member["parameter"],True)
            self._param_value(rule,member["value"],write=True)
            track=obj.FindCTrack(descid)
            if track is not None and track.GetTrackCategory()!=self.c4d.CTRACK_CATEGORY_VALUE: raise Rejected("not a value track")
        try:
            result=[self._upsert_key(member) for member in members]
            return {"value":[r["value"] for r in result],"interpolation":args["interpolation"]}
        except Exception:
            self.uncertain=True; raise

    def _create_ngons(self,args):
        obj=self.locate(args["object_id"])
        c4d=self.c4d
        mesh=self._read("get_mesh",{"object_id":args["object_id"]})
        if obj.GetTags() or obj.GetCTracks() or obj.GetNgonCount(): raise Rejected("tagless static non-n-gon mesh required")
        if any(len(p)!=3 for p in mesh["polygons"]): raise Rejected("triangulated source required")
        settings=c4d.BaseContainer()
        settings[c4d.MDATA_UNTRIANGULATE_NGONS]=True
        settings[c4d.MDATA_UNTRIANGULATE_ANGLE_RAD]=0.0001
        try:
            result=c4d.utils.SendModelingCommand(command=c4d.MCOMMAND_UNTRIANGULATE,list=[obj],
                mode=c4d.MODELINGCOMMANDMODE_ALL,bc=settings,doc=self.doc)
            if result is not True: raise RuntimeError("in-place n-gon modeling failed")
            obj.Message(c4d.MSG_UPDATE)
            base={"object_id":args["object_id"]}
            actual=self._read("get_ngons",base)
            if actual["ngon_count"]!=args["expected_ngons"]: raise RuntimeError("n-gon count mismatch")
            for key,record in list(self.edited.items()):
                if record[1].get("object_id")==args["object_id"] and record[0] in ("get_mesh","get_point","get_polygon","get_ngons"):
                    del self.edited[key]
            self.edited[("get_ngons",json.dumps(base,sort_keys=True))]=("get_ngons",base,actual)
            self.edited[("get_mesh",json.dumps(base,sort_keys=True))]=("get_mesh",base,self._read("get_mesh",base))
            return actual
        except Exception:
            self.uncertain=True; raise

    def _render_frames(self,args):
        if self.transaction is not None: raise Rejected("commit or roll back before rendering")
        if not 1<=args["last"]-args["first"]+1<=8: raise Rejected("render frame limit")
        c4d=self.c4d
        camera=self.locate(args["camera_id"])
        if camera.GetType()!=c4d.Ocamera: raise Rejected("camera required")
        before=observed_state(self.doc,self.c4d)
        # The reviewed bounded preview helper uses Standard and disables
        # file and multipass outputs. Full multipass output remains separate.
        from host.cinema4d.preview import render
        key=secrets.token_hex(16)
        target=self.workspace/("render-"+key)
        target.mkdir()
        frames=[]
        for frame in range(args["first"],args["last"]+1):
            clone=self.doc.GetClone(c4d.COPYFLAGS_NONE)
            if clone is None:raise RuntimeError("render clone failed")
            clone_camera=self.locate(args["camera_id"],doc=clone)
            clone.SetTime(c4d.BaseTime(frame,clone.GetFps()))
            if clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE) is False:
                raise RuntimeError("preview evaluation failed")
            receipt=render(clone,clone_camera,target/(str(frame)+".png"),args["width"],args["height"])
            frames.append({"frame":frame,**receipt})
        if observed_state(self.doc,self.c4d)!=before: raise RuntimeError("render mutated source document")
        if self.source_path is not None and digest(self.source_path)!=self.source_hash: raise RuntimeError("source changed")
        return {"render_id":key,"frames":frames}

    def _render_multipass(self,args):
        if self.transaction is not None: raise Rejected("commit or roll back before rendering")
        c4d=self.c4d
        camera=self.locate(args["camera_id"])
        if camera.GetType()!=c4d.Ocamera: raise Rejected("camera required")
        before=observed_state(self.doc,c4d)
        clone=self.doc.GetClone(c4d.COPYFLAGS_NONE)
        if clone is None: raise RuntimeError("render clone failed")
        clone_camera=self.locate(args["camera_id"],doc=clone)
        rd=clone.GetActiveRenderData()
        engine=rd[c4d.RDATA_RENDERENGINE]
        if engine not in (c4d.RDATA_RENDERENGINE_STANDARD,getattr(c4d,"VPrsrenderer",-1)):
            raise Rejected("unreviewed render engine")
        if not rd[c4d.RDATA_MULTIPASS_ENABLE] or rd.GetFirstMultipass() is None:
            raise Rejected("configured multipass list required")
        if engine!=c4d.RDATA_RENDERENGINE_STANDARD:
            effect=rd.GetFirstVideoPost(); found=False
            while effect is not None:
                if effect.GetType()==engine: found=True
                elif not effect.RenderEngineCheck(engine): raise Rejected("incompatible video post")
                effect=effect.GetNext()
            if not found: raise Rejected("renderer effect missing")
        draw=clone.GetRenderBaseDraw()
        if draw is None: raise Rejected("render camera context unavailable")
        draw.SetSceneCamera(clone_camera)
        clone.SetTime(c4d.BaseTime(args["frame"],clone.GetFps()))
        clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE)
        settings=rd.GetDataInstance()
        settings[c4d.RDATA_XRES]=float(args["width"])
        settings[c4d.RDATA_YRES]=float(args["height"])
        settings[c4d.RDATA_FRAMESEQUENCE]=c4d.RDATA_FRAMESEQUENCE_CURRENTFRAME
        settings[c4d.RDATA_SAVEIMAGE]=False
        settings[c4d.RDATA_MULTIPASS_SAVEIMAGE]=False
        if hasattr(c4d,"RDATA_PROJECTFILESAVE"): settings[c4d.RDATA_PROJECTFILESAVE]=False
        bitmap=c4d.bitmaps.AllocateRenderBitmap(settings)
        if bitmap is None or c4d.documents.RenderDocument(clone,settings,bitmap,c4d.RENDERFLAGS_EXTERNAL)!=c4d.RENDERRESULT_OK:
            raise RuntimeError("multipass render failed")
        layers=bitmap.GetLayers(c4d.MPB_GETLAYERS_IMAGE)
        if not 2<=len(layers)<=32: raise RuntimeError("expected bounded image pass layers")
        from host.cinema4d.preview import png_receipt
        key=secrets.token_hex(16)
        target=self.workspace/("multipass-"+key)
        target.mkdir()
        artifacts=[]
        for index,layer in enumerate(layers):
            path=target/(str(index)+".png")
            if (layer.GetBw(),layer.GetBh())!=(args["width"],args["height"]) or layer.Save(str(path),c4d.FILTER_PNG)!=c4d.IMAGERESULT_OK:
                raise RuntimeError("pass export failed")
            artifacts.append({"layer":index,**png_receipt(path,args["width"],args["height"])})
        if observed_state(self.doc,c4d)!=before or (self.source_path is not None and digest(self.source_path)!=self.source_hash):
            raise RuntimeError("render changed source state")
        return {"render_id":key,"frame":args["frame"],"layers":artifacts}

    def _save_verified(self,path):
        c4d=self.c4d
        if path.exists() or path.is_symlink(): raise Rejected("output already exists")
        before=observed_state(self.doc,self.c4d)
        if not c4d.documents.SaveDocument(self.doc,str(path),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
            raise RuntimeError("external scene save failed")
        loaded,_=load_external(c4d,path)
        if observed_state(loaded,self.c4d)!=before or topology(loaded)!=self.initial_topology: raise RuntimeError("saved scene observed structure mismatch")
        for reader,args,expected in self.edited.values():
            actual=self._read(reader,args,loaded)
            if actual.keys()!=expected.keys() or any(not close(actual[k],v) for k,v in expected.items()):
                raise RuntimeError("saved edit readback mismatch")
        if self.source_path is not None and digest(self.source_path)!=self.source_hash: raise RuntimeError("source changed")
        return loaded

    def _control(self,name):
        if name=="begin_edit_transaction":
            if self.transaction is not None: raise Rejected("transaction already active")
            temp=tempfile.TemporaryDirectory(prefix="external-undo-",dir=self.workspace)
            path=Path(temp.name)/"snapshot.c4d"
            try:
                self._save_verified(path)
                self.transaction=(temp,path,digest(path),dict(self.edited),observed_state(self.doc,self.c4d),list(self.object_order),self.initial_topology,list(self.material_order))
                self.before_edits={}
            except Exception:
                temp.cleanup(); raise
            return {"active":True}
        if name in ("commit_edit_transaction","rollback_edit_transaction"):
            if self.transaction is None: raise Rejected("no transaction")
            temp,path,sha,edits,state,order,old_topology,material_order=self.transaction
            if name=="rollback_edit_transaction":
                if digest(path)!=sha: raise RuntimeError("rollback snapshot changed")
                restored,_=load_external(self.c4d,path)
                if observed_state(restored,self.c4d)!=state or topology(restored)!=old_topology:
                    raise RuntimeError("rollback state mismatch")
                self.object_order=order
                self.material_order=material_order
                self.initial_topology=old_topology
                for reader,args,expected in [*edits.values(),*self.before_edits.values()]:
                    if "object_id" in args and int(args["object_id"].split(":")[-1]) not in order: continue
                    if "material_id" in args and int(args["material_id"].split(":m")[-1]) not in material_order: continue
                    actual=self._read(reader,args,restored)
                    if any(not close(actual[k],v) for k,v in expected.items()): raise RuntimeError("rollback edit mismatch")
                self.doc=restored; self.edited=edits; self.uncertain=False
            elif self.uncertain: raise Rejected("uncertain transaction must roll back")
            self.transaction=None; self.before_edits={}; temp.cleanup()
            return {"active":False}
        if self.transaction is not None: raise Rejected("commit or roll back before saving")
        if name=="package_scene": return self._package()
        key=secrets.token_hex(16)
        path=self.workspace/(key+".c4d")
        self._save_verified(path)
        return {"checkpoint_id":key,"sha256":digest(path),"verified":True}

    def _package(self):
        c4d=self.c4d
        info=self._inspect_assets(self.doc)
        if not info["complete"]: raise Rejected("unresolved source assets")
        key=secrets.token_hex(16)
        target=self.workspace/("project-"+key)
        if target.exists(): raise Rejected("project destination exists")
        before=observed_state(self.doc,self.c4d)
        assets=[];missing=[]
        flags=c4d.SAVEPROJECT_ASSETS|c4d.SAVEPROJECT_SCENEFILE|c4d.SAVEPROJECT_DONTTOUCHDOCUMENT|c4d.SAVEPROJECT_ASSETLINKS_COPY_FILEASSETS|c4d.SAVEPROJECT_ASSETLINKS_COPY_NODEASSETS
        if not c4d.documents.SaveProject(self.doc,flags,str(target),assets,missing) or missing:
            raise RuntimeError("project packaging failed")
        files=[]
        total_bytes=0
        for path in target.rglob("*"):
            if path.is_symlink(): raise RuntimeError("package symlink")
            if path.is_file():
                total_bytes+=path.stat().st_size
                if len(files)>=8192 or total_bytes>8*1024**3: raise RuntimeError("package artifact limit")
                files.append({"name":str(path.relative_to(target)).replace("\\","/"),"sha256":digest(path)})
        scenes=[p for p in target.glob("*.c4d") if p.is_file()]
        if len(scenes)!=1: raise RuntimeError("expected one packaged scene")
        reopened,_=load_external(c4d,scenes[0])
        if observed_state(reopened,self.c4d)!=before or observed_state(self.doc,self.c4d)!=before:
            raise RuntimeError("package readback mismatch")
        if self.source_path is not None and digest(self.source_path)!=self.source_hash: raise RuntimeError("source changed")
        isolated_count=self._isolated_assets(reopened,target)
        return {"project_id":key,"files":sorted(files,key=lambda x:x["name"]),"isolated_assets":isolated_count,"verified":True}

    def prepare(self,capability_id,arguments):
        self.check()
        row=self.rows.get(capability_id)
        if row is None or type(arguments) is not dict: raise Rejected("unknown capability or invalid arguments")
        fields=row["input_schema"]["properties"]
        if set(fields)!=set(arguments): raise Rejected("invalid argument fields")
        return row,{key:validate_value(arguments[key],schema) for key,schema in fields.items()}

    def invoke(self,capability_id,arguments):
        row,args=self.prepare(capability_id,arguments)
        name=row["name"]
        if self.uncertain and name!="rollback_edit_transaction": raise Rejected("external session quarantined")
        # The existing property interface also accepts a scoped material
        # receiver. Internally use material_id for the shared snapshot journal.
        if name in ("inspect_description","discover_parameters","get_parameter","set_parameter") and args["object_id"].startswith(self.namespace+":m"):
            args={**args};args["material_id"]=args.pop("object_id")
        # Canonicalize reviewed aliases before journaling edits.
        if name in ("get_parameter","set_parameter") and args["parameter"].startswith(PROPERTY_PREFIX):
            material="material_id" in args
            canonical_name,_,_=self._property_token(self.locate(args["material_id"] if material else args["object_id"],material),args["parameter"],name=="set_parameter")
            if canonical_name is not None:args={**args,"parameter":canonical_name}
        if row.get("native_call_family"):
            from host.cinema4d.native_call_family import read,write
            values=[args["a"+str(i)] for i in range(len(row["arguments"]))]
            return (read if row["effect"]=="read" else write)(self,args["receiver_id"],row,values)
        if row.get("kind")=="native_signature" and row["effect"]=="read":
            from host.cinema4d.sdk_methods import invoke
            return invoke(self,args["receiver_id"],row["id"],[args["a"+str(i)] for i in range(len(row["arguments"]))])
        if row["effect"]=="read": return self._read(name,args)
        # Conservative revocation even for a rejected edit. Never let a
        # wrapper survive an SDK mutation or whole-document rollback.
        self.resource_leases.invalidate()
        if name in ("begin_edit_transaction","commit_edit_transaction","rollback_edit_transaction","save_scene","package_scene"):
            try: return self._control(name)
            except Rejected: raise
            except Exception:
                self.uncertain=True; raise
        if self.transaction is None: raise Rejected("external writes require an active transaction")
        if name=="create_attached_resource":
            from host.cinema4d.attached_resources import create
            return create(self,args)
        if name=="create_skin_weights":
            from host.cinema4d.skin_weights import create
            return create(self,args)
        if name=="create_linear_spline":
            return self._create_linear_spline(args)
        if name=="create_polygon_mesh":
            return self._create_polygon_mesh(args)
        if name=="attach_color_bitmap":
            return self._attach_color_bitmap(args)
        if name in ("create_standard_material","assign_standard_material"):
            return self._material_structure(name,args)
        if name in ("reparent_object","duplicate_object","delete_object"):
            return self._structure(name,args)
        if name in ("duplicate_subtree","delete_subtree","create_reviewed_object"):
            return self._reviewed_structure(name,args)
        if name=="triangulate_uv_mesh": return self._triangulate_uv(args)
        if name=="create_ngons": return self._create_ngons(args)
        if name in ("edit_reviewed_graph","edit_native_graph"): return self._edit_graph(args,dynamic=name=="edit_native_graph")
        if name=="upsert_vector_keyframe": return self._vector_key(args)
        if name=="upsert_keyframe":
            return self._upsert_key(args)
        if name=="triangulate_mesh":
            mesh=self._read("get_mesh",args)
            faces=[]
            for face in mesh["polygons"]:
                if len(face)==3: faces.append(face)
                else: faces.extend((face[:3],[face[0],face[2],face[3]]))
            return self.invoke(self.by_name["replace_mesh"],{**args,"points":mesh["points"],"polygons":faces})
        if row.get("kind")=="native_signature":
            from host.cinema4d.sdk_methods import prepare_writer
            reader,base,before,desired,mutate=prepare_writer(self,{"receiver_id":args["receiver_id"],
                "method_id":row["id"],"arguments":[args["a"+str(i)] for i in range(len(row["arguments"]))]})
        elif name=="append_resource_link":
            from host.cinema4d.sdk_links import prepare_append
            reader,base,before,desired,mutate=prepare_append(self,args)
        elif name=="replace_skin_weights":
            from host.cinema4d.skin_weights import prepare_replace
            reader,base,before,desired,mutate=prepare_replace(self,args)
        else:reader,base,before,desired,mutate=self._prepare_write(name,args)
        edit_key=(reader,json.dumps(base,sort_keys=True))
        # Capture the original value from the snapshot, not the possibly
        # reparented or otherwise edited live resource.
        if edit_key not in self.before_edits:
            _,snapshot,_,_,_,order,old_topology,material_order=self.transaction
            if (("object_id" not in base or int(base["object_id"].split(":")[-1]) in order) and
                ("material_id" not in base or int(base["material_id"].split(":m")[-1]) in material_order)):
                original,_=load_external(self.c4d,snapshot)
                saved_order,saved_topology,saved_materials=self.object_order,self.initial_topology,self.material_order
                try:
                    self.object_order,self.initial_topology,self.material_order=order,old_topology,material_order
                    self.before_edits[edit_key]=(reader,base,self._read(reader,base,original))
                except Rejected:
                    pass
                finally: self.object_order,self.initial_topology,self.material_order=saved_order,saved_topology,saved_materials
        try:
            mutate()
            actual=self._read(reader,base)
            if actual.keys()!=desired.keys() or any(not close(actual[k],v) for k,v in desired.items()):
                raise RuntimeError("external edit readback mismatch")
            self.edited[edit_key]=(reader,base,actual)
            if name=="set_bitmap_asset":
                material_args={"material_id":args["material_id"]}
                tracked=("get_color_bitmap",json.dumps(material_args,sort_keys=True))
                if tracked in self.edited:
                    self.edited[tracked]=("get_color_bitmap",material_args,self._read("get_color_bitmap",material_args))
            # Refresh a previously recorded whole mesh after individual edits.
            if name=="set_keyframe":
                old=("get_keyframe_interpolation",json.dumps(base,sort_keys=True))
                if old in self.edited: self.edited[old]=("get_keyframe_interpolation",base,self._read("get_keyframe_interpolation",base))
            if reader in ("get_point","get_polygon") and "object_id" in base:
                mesh_args={"object_id":base["object_id"]}
                full=("get_mesh",json.dumps(mesh_args,sort_keys=True))
                if full in self.edited: self.edited[full]=("get_mesh",mesh_args,self._read("get_mesh",mesh_args))
                spline=("get_linear_spline",json.dumps(mesh_args,sort_keys=True))
                if spline in self.edited:self.edited[spline]=("get_linear_spline",mesh_args,self._read("get_linear_spline",mesh_args))
            return actual
        except Exception:
            self.uncertain=True; raise

    def close(self):
        self.check()
        if self.transaction is not None: raise Rejected("active transaction")
        self.resource_leases.invalidate()
        self.closed=True; self.doc=None

def register(server,editor,owner):
    """The same four generic MCP tools, scoped to a trusted external editor.
    Run the server on the owner event loop; no worker invokes SDK objects.
    """
    if owner.editor is not editor: raise ValueError("external owner mismatch")
    @server.tool()
    async def search_capabilities(query:str="")->dict:
        editor.check()
        if len(query)>128: raise Rejected("query too long")
        return {"capabilities":[r for r in owner.rows.values() if query==r["id"] or all(
            w in (r["name"]+" "+r["description"]).casefold() for w in query.casefold().split())]}
    @server.tool()
    async def describe_capability(capability_id:str)->dict:
        editor.check()
        row=owner.rows.get(capability_id)
        if row is None: raise Rejected("unknown capability")
        return {"capability":row,"input_schema":row["input_schema"],"output_schema":row["output_schema"]}
    @server.tool()
    async def invoke_capability(capability_id:str,arguments:dict)->dict:
        return {"capability_id":capability_id,"result":owner.invoke(capability_id,arguments)}
    @server.tool()
    async def invoke_batch(calls:list[dict])->dict:
        if not 1<=len(calls)<=8: raise Rejected("batch limit")
        prepared=[]
        for call in calls:
            if set(call)!={"capability_id","arguments"}: raise Rejected("invalid batch item")
            prepared.append(editor.prepare(call["capability_id"],call["arguments"]))
        active=editor.transaction is not None
        for row,_ in prepared:
            name=row["name"]
            if name=="begin_edit_transaction":
                if active: raise Rejected("nested transaction")
                active=True
            elif name in ("commit_edit_transaction","rollback_edit_transaction"):
                if not active: raise Rejected("no transaction")
                active=False
            elif name in ("save_scene","package_scene"):
                if active: raise Rejected("transaction active")
            elif row["effect"]=="write" and not active: raise Rejected("external writes require transaction")
        outcomes=[]; failed=False
        for row,args in prepared:
            if failed: outcomes.append({"capability_id":row["id"],"status":"not_executed"}); continue
            try: outcomes.append({"capability_id":row["id"],"status":"verified","result":owner.invoke(row["id"],args)})
            except Rejected:
                failed=True; outcomes.append({"capability_id":row["id"],"status":"rejected"})
            except Exception:
                failed=True; outcomes.append({"capability_id":row["id"],"status":"state_uncertain"})
        return {"completed":not failed,"outcomes":outcomes}

def verify_external_editor(c4d,workspace):
    """Licensed mixed-scene round trip without rebuilding the source scene."""
    workspace=Path(workspace)
    source=workspace/"mixed-external.c4d"
    doc=c4d.documents.BaseDocument(); doc.SetFps(30)
    root=c4d.BaseObject(c4d.Onull); root.SetName("Assembly")
    mesh=c4d.PolygonObject(4,1); mesh.SetName("Original quad")
    mesh.SetAllPoints([c4d.Vector(0,0,0),c4d.Vector(100,0,0),c4d.Vector(100,100,0),c4d.Vector(0,100,0)])
    mesh.SetPolygon(0,c4d.CPolygon(0,1,2,3)); mesh.Message(c4d.MSG_UPDATE)
    doc.InsertObject(root); doc.InsertObject(mesh,parent=root)
    uv=c4d.UVWTag(1); mesh.InsertTag(uv)
    uv.SetSlow(0,c4d.Vector(0,0,0),c4d.Vector(1,0,0),c4d.Vector(1,1,0),c4d.Vector(0,1,0))
    uvmesh=c4d.PolygonObject(4,1); uvmesh.SetName("UVW quad")
    uvmesh.SetAllPoints([c4d.Vector(0,0,0),c4d.Vector(100,0,0),c4d.Vector(100,100,0),c4d.Vector(0,100,0)])
    uvmesh.SetPolygon(0,c4d.CPolygon(0,1,2,3)); uvmesh.Message(c4d.MSG_UPDATE)
    doc.InsertObject(uvmesh,parent=root)
    uvtag=c4d.UVWTag(1); uvmesh.InsertTag(uvtag)
    uvtag.SetSlow(0,c4d.Vector(0,0,0),c4d.Vector(1,0,0),c4d.Vector(1,1,0),c4d.Vector(0,1,0))
    plain=c4d.PolygonObject(4,1); plain.SetName("Modeling quad")
    plain.SetAllPoints([c4d.Vector(0,0,0),c4d.Vector(100,0,0),c4d.Vector(100,100,0),c4d.Vector(0,100,0)])
    plain.SetPolygon(0,c4d.CPolygon(0,1,2,3)); plain.Message(c4d.MSG_UPDATE)
    doc.InsertObject(plain,parent=root)
    sphere=c4d.BaseObject(c4d.Osphere); sphere.SetName("Animated sphere")
    doc.InsertObject(sphere,pred=root)
    descid=c4d.DescID(c4d.DescLevel(c4d.PRIM_SPHERE_RAD,c4d.DTYPE_REAL,0))
    track=c4d.CTrack(sphere,descid)
    sphere.InsertTrackSorted(track)
    curve=track.GetCurve()
    for frame,value in ((0,100.0),(30,200.0)):
        result=curve.AddKey(c4d.BaseTime(frame,30))
        result["key"].SetValue(curve,value)
    material=c4d.BaseMaterial(c4d.Mmaterial); material.SetName("Original material")
    material[c4d.MATERIAL_COLOR_COLOR]=c4d.Vector(.1,.2,.3)
    doc.InsertMaterial(material)
    tag=c4d.TextureTag(); tag.SetMaterial(material); mesh.InsertTag(tag)
    if not c4d.documents.SaveDocument(doc,str(source),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("mixed external fixture save failed")
    sha=digest(source)
    editor=ExternalEditor.open(c4d,source,workspace/"mixed-output")
    call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
    info=call("inventory")
    by_name={r["name"]:r["object_id"] for r in info["objects"]}
    mesh_id=by_name["Original quad"]; sphere_id=by_name["Animated sphere"]
    mat=info["materials"][0]["material_id"]
    plain_id=by_name["Modeling quad"]
    uv_id=by_name["UVW quad"]
    root_id=by_name["Assembly"]
    initial_render=call("get_render_settings")
    if info["fps"]!=30 or call("sdk.polygon.GetPolygon",receiver_id=mesh_id,a0=0)!={"value":[0,1,2,3]}:
        raise RuntimeError("mixed external import mismatch")
    call("begin_edit_transaction")
    call("triangulate_uv_mesh",object_id=uv_id)
    if call("get_uv",object_id=uv_id,index=1)["corners"]!=[[0.,0.,0.],[1.,1.,0.],[0.,1.,0.],[0.,1.,0.]]:
        raise RuntimeError("UVW remap conformance failed")
    call("upsert_vector_keyframe",object_id=root_id,channel="scale",frame=15,value=[1.,1.2,1.4],interpolation="linear")
    call("reparent_object",object_id=plain_id,parent_id="")
    clone=call("duplicate_object",object_id=plain_id,name="Clone")["object_id"]
    call("delete_object",object_id=clone)
    call("triangulate_mesh",object_id=plain_id)
    if call("get_geometry",object_id=plain_id)["polygons"]!=2: raise RuntimeError("triangulation failed")
    call("set_uv",object_id=mesh_id,index=0,corners=[[0,0,0],[.5,0,0],[.5,.5,0],[0,.5,0]])
    call("set_render_size",width=640,height=480)
    call("upsert_keyframe",object_id=sphere_id,parameter="sphere.radius",frame=15,value=175.0,interpolation="linear")
    call("sdk.point.SetPoint",receiver_id=mesh_id,a0=0,a1=[.125,.25,.5])
    call("set_material_color",material_id=mat,value=[.3,.4,.5])
    call("set_keyframe",object_id=sphere_id,parameter="sphere.radius",frame=30,value=250.5)
    call("rollback_edit_transaction")
    if call("sdk.point.GetPoint",receiver_id=mesh_id,a0=0)!={"value":[0.0,0.0,0.0]} or call("get_keyframe",object_id=sphere_id,parameter="sphere.radius",frame=30)!={"value":200.0}:
        raise RuntimeError("mixed external undo mismatch")
    if call("get_geometry",object_id=uv_id)["polygons"]!=1 or call("get_geometry",object_id=plain_id)["polygons"]!=1 or call("get_render_settings")!=initial_render:
        raise RuntimeError("structural rollback mismatch")
    call("begin_edit_transaction")
    call("triangulate_mesh",object_id=plain_id)
    call("sdk.point.SetPoint",receiver_id=mesh_id,a0=0,a1=[.125,.25,.5])
    call("set_keyframe",object_id=sphere_id,parameter="sphere.radius",frame=30,value=250.5)
    call("upsert_keyframe",object_id=sphere_id,parameter="sphere.radius",frame=15,value=175.0,interpolation="linear")
    call("set_render_size",width=640,height=480)
    call("upsert_vector_keyframe",object_id=root_id,channel="rotation",frame=15,value=[0.,.2,.4],interpolation="linear")
    call("commit_edit_transaction")
    result=call("save_scene")
    if not result["verified"] or digest(source)!=sha: raise RuntimeError("mixed external source changed")
    editor.close()
    asset_evidence=verify_asset_package(c4d,workspace)
    return {"asset_package":asset_evidence,"verified":True,"fps":30,"quad_mesh":True,"material":True,"existing_animation_key":True,"new_scalar_key":True,"hierarchy_edits":True,"triangulation":True,"uvw":True,"uvw_remap":True,"vector_keys":True,"render_settings":True,"rollback":True,"source_preserved":True}

def verify_asset_package(c4d,workspace):
    """Licensed file-asset round trip with independently checked bytes."""
    root=Path(workspace)/"asset-conformance"
    root.mkdir()
    texture=root/"source-texture.png"
    bitmap=c4d.bitmaps.BaseBitmap()
    if bitmap.Init(16,16,24)!=c4d.IMAGERESULT_OK: raise RuntimeError("texture allocation")
    for y in range(16):
        for x in range(16): bitmap.SetPixel(x,y,x*16,y*16,128)
    if bitmap.Save(str(texture),c4d.FILTER_PNG)!=c4d.IMAGERESULT_OK: raise RuntimeError("texture save")
    texture_hash=digest(texture)
    # The trusted fixture provisions only the texture bytes; the editor
    # constructs the native scene and all links via the reviewed contracts.
    from host.cinema4d.agent_jobs import primitive_factories
    assets={"texture":texture}
    editor=ExternalEditor.new(c4d,root/"build",assets=assets,resource_rules=primitive_factories(c4d))
    call=lambda operation,**args:editor.invoke(editor.by_name[operation],args)
    call("begin_edit_transaction")
    material=call("create_standard_material",name="Texture material",color=[1.,1.,1.])["material_id"]
    receipt=call("attach_color_bitmap",material_id=material,asset="texture")
    if receipt!={"asset":"texture","sha256":texture_hash,"enabled":True}:raise RuntimeError("bitmap receipt mismatch")
    obj=call("create_reviewed_object",factory="cube",parent_id="",name="Textured cube")["object_id"]
    call("assign_standard_material",object_id=obj,material_id=material)
    call("commit_edit_transaction")
    saved=call("save_scene")
    source=editor.workspace/(saved["checkpoint_id"]+".c4d")
    source_hash=digest(source)
    editor.close()
    editor=ExternalEditor.open(c4d,source,root/"output",assets=assets)
    receipt=editor.invoke(editor.by_name["package_scene"],{})
    if (not receipt["verified"] or receipt["isolated_assets"]<1 or
        not any(f["sha256"]==texture_hash for f in receipt["files"]) or
        digest(texture)!=texture_hash or digest(source)!=source_hash):
        raise RuntimeError("asset package conformance mismatch")
    editor.close()
    return {"verified":True,"texture_sha256":texture_hash,"source_preserved":True}
