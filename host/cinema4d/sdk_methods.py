"""Direct SDK reader interpreter for a reviewed signature family.

Never resolve a method name supplied by an agent. Only local contract
metadata chooses the SDK method. Values and object references are copied
or scoped; no raw SDK object or native pointer leaves the owner thread.
"""
import math
from host.cinema4d.external_document import inventory,matrix
from host.cinema4d.external_editor import Rejected,vec

def receiver(editor,ident,doc=None):
    if isinstance(ident,str) and ident.startswith(editor.namespace+":r"):
        if doc is not None and doc is not editor.doc:raise Rejected("nested lease is not durable")
        return editor.resource_leases.resolve(ident)
    material=isinstance(ident,str) and ident.startswith(editor.namespace+":m")
    return editor.locate(ident,material,doc=doc),material

def supports(editor,obj,material,row):
    kind=row["receiver"]
    if type(material) is str:
        return row["effect"]=="read" and (kind==material or (kind=="node" and material in ("tag","shader","track")))
    if kind=="node":return True
    if kind=="material":return material
    if material:return False
    if kind in ("tag","shader","track","curve","key"):return False
    if kind=="object":return True
    cls=getattr(editor.c4d,{"point":"PointObject","polygon":"PolygonObject","spline":"SplineObject"}[kind],None)
    return isinstance(cls,type) and isinstance(obj,cls)

def discover(editor,ident):
    editor.check()
    obj,family=editor.resource_leases.resolve(ident)
    material=family if family not in ("object","material") else family=="material"
    from host.cinema4d.native_call_family import available
    rows=[row for row in editor.rows.values() if row.get("kind")=="native_signature"
          and (available(editor,ident,row) if row.get("native_call_family") else
               supports(editor,obj,material,row) and callable(getattr(obj,row["method"],None)))]
    from collections import Counter
    names=Counter(row["method"] for row in rows)
    return {"methods":rows,"by_name":{row["method"]:row["id"] for row in rows if names[row["method"]]==1}}

def invoke(editor,ident,method_id,args,*,doc=None):
    editor.check()
    doc=editor.doc if doc is None else doc
    obj,material=receiver(editor,ident,doc)
    row=editor.rows.get(method_id)
    if row is None or row.get("kind")!="native_signature" or row["effect"]!="read" or not supports(editor,obj,material,row):raise Rejected("unreviewed SDK reader")
    if type(args) is not list or len(args)!=len(row["arguments"]):raise Rejected("SDK reader arity")
    if any(kind!="integer" or type(value) is not int or not -2147483648<=value<=2147483647
           for kind,value in zip(row["arguments"],args)):
        raise Rejected("SDK reader argument type")
    if row["guard"] in ("point_index","polygon_index"):
        count=obj.GetPointCount() if row["guard"]=="point_index" else obj.GetPolygonCount()
        if type(count) is not int or not 0<=count<=1_000_000 or not 0<=args[0]<count:
            raise Rejected("SDK reader index")
    function=getattr(obj,row["method"],None)
    if not callable(function):raise Rejected("SDK reader unavailable")
    kind=row["result"]
    # Count before requesting a native array, so a huge scene does not
    # allocate an unbounded Python copy just to discover its length.
    if kind in ("vector_array","polygon_array"):
        counter=getattr(obj,"GetPointCount" if kind=="vector_array" else "GetPolygonCount",None)
        if not callable(counter):raise Rejected("SDK array count unavailable")
        count=counter()
        if type(count) is not int or not 0<=count<=4096:raise Rejected("SDK array budget")
    value=function(*args)
    if kind=="object_ref":
        if value is None:value=""
        else:
            rows,_,_=inventory(doc)
            matches=[ident for ident,(native,_) in zip(editor.object_order,rows) if native==value]
            if len(matches)!=1:raise Rejected("SDK result outside scoped document")
            value=editor.oid(matches[0])
    elif kind=="material_ref":
        if value is None:value=""
        else:
            materials=doc.GetMaterials()
            matches=[ident for ident,native in zip(editor.material_order,materials) if native==value]
            if len(materials)!=len(editor.material_order) or len(matches)!=1:raise Rejected("SDK material result outside scoped document")
            value=editor.oid(matches[0],True)
    elif kind=="vector_array":
        if type(value) not in (list,tuple) or len(value)!=count:raise RuntimeError("SDK point array length")
        value=[vec(v) for v in value]
        if any(len(v)!=3 or any(not math.isfinite(n) or abs(n)>1e9 for n in v) for v in value):
            raise RuntimeError("SDK point array result")
    elif kind=="polygon_array":
        if type(value) not in (list,tuple) or len(value)!=count:raise RuntimeError("SDK polygon array length")
        value=[[p.a,p.b,p.c] if p.c==p.d else [p.a,p.b,p.c,p.d] for p in value]
        points=obj.GetPointCount()
        if any(type(i) is not int or not 0<=i<points for face in value for i in face):
            raise RuntimeError("invalid native polygon array")
    elif kind=="polygon":
        value=[value.a,value.b,value.c] if value.c==value.d else [value.a,value.b,value.c,value.d]
        if any(type(i) is not int or not 0<=i<obj.GetPointCount() for i in value):
            raise RuntimeError("invalid native polygon result")
    elif kind in ("vector","matrix"):
        value=vec(value) if kind=="vector" else list(matrix(value))
        if len(value)!=(3 if kind=="vector" else 12) or any(not math.isfinite(v) for v in value):
            raise RuntimeError("SDK reader nonfinite result")
    elif kind=="boolean":
        if type(value) is not bool:raise RuntimeError("SDK reader result type")
    elif kind in ("float","time_seconds"):
        if kind=="time_seconds":value=value.Get()
        if type(value) not in (int,float) or not math.isfinite(value):raise RuntimeError("SDK reader float result")
    elif kind in ("integer","count"):
        if type(value) is not int or not -2147483648<=value<=2147483647 or (kind=="count" and not 0<=value<=1_000_000):
            raise RuntimeError("SDK reader integer result")
    elif kind=="text":
        if type(value) is not str or len(value)>4096 or "\0" in value:raise RuntimeError("SDK reader text result")
    else:raise RuntimeError("unsupported SDK reader result")
    return {"value":value}


def prepare_writer(editor,args):
    """Compile a reviewed direct mutation into the shared edit journal."""
    editor.check()
    obj,material=receiver(editor,args["receiver_id"])
    row=editor.rows.get(args["method_id"])
    if row is None or row.get("kind")!="native_signature" or row["effect"]!="write" or not supports(editor,obj,material,row):raise Rejected("unreviewed SDK writer")
    if editor.transaction is None:raise Rejected("SDK writer requires transaction")
    if obj.GetCTracks() and row["readback"]!="get_name":raise Rejected("animated resource requires animation edit")
    values=args["arguments"]
    if type(values) is not list or len(values)!=len(row["arguments"]):raise Rejected("SDK writer arity")
    native=[];canonical=[]
    for i,(kind,value) in enumerate(zip(row["arguments"],values)):
        if kind=="integer":
            if type(value) is not int:raise Rejected("SDK writer integer")
            bounds=(0,999999) if i==0 and row["guard"] in ("point_index","polygon_index") else row["bounds"]
            if not bounds[0]<=value<=bounds[1]:raise Rejected("SDK writer integer bounds")
            native.append(value);canonical.append(value)
        elif kind=="float":
            if type(value) not in (int,float) or not math.isfinite(value) or not row["bounds"][0]<=value<=row["bounds"][1]:
                raise Rejected("SDK writer float bounds")
            native.append(float(value));canonical.append(value)
        elif kind=="boolean":
            if type(value) is not bool:raise Rejected("SDK writer boolean")
            native.append(value);canonical.append(value)
        elif kind=="vector":
            if (type(value) is not list or len(value)!=3 or any(type(v) not in (int,float) or
                not math.isfinite(v) or not row["bounds"][0]<=v<=row["bounds"][1] for v in value)):
                raise Rejected("SDK writer vector bounds")
            native.append(editor.c4d.Vector(*value));canonical.append(value)
        elif kind=="matrix":
            if (type(value) is not list or len(value)!=12 or any(type(v) not in (int,float) or
                not math.isfinite(v) or not row["bounds"][0]<=v<=row["bounds"][1] for v in value)):
                raise Rejected("SDK writer matrix bounds")
            native.append(editor.c4d.Matrix(*[editor.c4d.Vector(*value[j:j+3]) for j in range(0,12,3)]))
            canonical.append(value)
        elif kind=="vector_array":
            if (type(value) is not list or len(value)!=obj.GetPointCount() or not 1<=len(value)<=4096 or
                obj.GetTags() or obj.GetNgonCount() or any(type(v) is not list or len(v)!=3 or
                any(type(n) not in (int,float) or not math.isfinite(n) or not row["bounds"][0]<=n<=row["bounds"][1] for n in v)
                for v in value)):
                raise Rejected("SDK writer requires same-size tagless non-n-gon point array")
            native.append([editor.c4d.Vector(*v) for v in value]);canonical.append(value)
        elif kind=="polygon":
            if (type(value) is not list or len(value) not in (3,4) or
                any(type(i) is not int or not 0<=i<obj.GetPointCount() for i in value) or
                len(set(value))!=len(value)):
                raise Rejected("invalid native polygon indices")
            if callable(getattr(obj,"GetNgonCount",None)) and obj.GetNgonCount():
                raise Rejected("direct polygon edits on n-gon topology are not reviewed")
            native.append(editor.c4d.CPolygon(*(value if len(value)==4 else value+[value[-1]])))
            canonical.append(value)
        elif kind=="text":
            if type(value) is not str or not 1<=len(value)<=256 or "\0" in value:raise Rejected("SDK writer text")
            native.append(value);canonical.append(value)
        else:raise Rejected("unsupported SDK writer argument")
    base={"material_id" if material else "object_id":args["receiver_id"]}
    if row["guard"] in ("point_index","polygon_index"):
        count=obj.GetPointCount() if row["guard"]=="point_index" else obj.GetPolygonCount()
        if type(count) is not int or not 0<=count<=1_000_000 or not 0<=values[0]<count:
            raise Rejected("SDK writer index")
        base["index"]=values[0]
    if row["readback"]=="_native_reader_value":
        if material:
            if obj.GetFirstShader() is not None:raise Rejected("local material writer requires empty shader tree")
        elif obj.GetTags() or obj.GetDown() is not None:
            raise Rejected("local native writer requires a static tagless leaf")
        base={"material_id" if material else "object_id":args["receiver_id"],"reader_id":row["reader_id"],"arguments":canonical[:-1]}
    function=getattr(obj,row["method"],None)
    if not callable(function):raise Rejected("SDK writer unavailable")
    reader=row["readback"];before=editor._read(reader,base)
    desired={**before,row["field"]:canonical[-1]}
    def mutate():
        function(*native)
        if material and row["method"]=="SetName":
            # Material names participate in the topology identity proof.
            # Permit only the exact reviewed rename; no reordered or replaced
            # native material may be silently accepted.
            from host.cinema4d.external_editor import topology
            objects,materials=editor.initial_topology
            index=editor.material_order.index(int(args["receiver_id"].split(":m")[-1]))
            expected=list(materials);expected[index]=(expected[index][0],canonical[-1])
            if topology(editor.doc)!=(objects,expected) or editor.doc.GetMaterials()[index]!=obj:
                raise RuntimeError("material rename topology mismatch")
            editor.initial_topology=(objects,expected)
        if row["guard"] in ("point_index","polygon_index") or row["readback"] in ("_native_reader_value","get_mesh"):
            obj.Message(editor.c4d.MSG_UPDATE)
        if row["readback"]=="get_mesh":
            # Whole mesh observation supersedes earlier individual point edits.
            for key,record in list(editor.edited.items()):
                if record[0]=="get_point" and record[1].get("object_id")==args["receiver_id"]:
                    del editor.edited[key]
    return reader,base,before,desired,mutate
