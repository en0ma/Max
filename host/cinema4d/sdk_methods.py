"""Direct SDK reader interpreter for a reviewed signature family.

Never resolve a method name supplied by an agent. Only local contract
metadata chooses the SDK method. Values and object references are copied
or scoped; no raw SDK object or native pointer leaves the owner thread.
"""
import math
from host.cinema4d.external_document import inventory,matrix
from host.cinema4d.external_editor import Rejected,vec

def receiver(editor,ident):
    material=isinstance(ident,str) and ident.startswith(editor.namespace+":m")
    return editor.locate(ident,material),material

def supports(editor,obj,material,row):
    kind=row["receiver"]
    if kind=="node":return True
    if material:return False
    if kind=="object":return True
    cls=getattr(editor.c4d,{"point":"PointObject","polygon":"PolygonObject","spline":"SplineObject"}[kind],None)
    return isinstance(cls,type) and isinstance(obj,cls)

def discover(editor,ident):
    editor.check()
    obj,material=receiver(editor,ident)
    rows=[row for row in editor.rows.values() if row.get("kind")=="native_signature"
          and supports(editor,obj,material,row) and callable(getattr(obj,row["method"],None))]
    return {"methods":rows,"by_name":{row["method"]:row["id"] for row in rows}}

def invoke(editor,ident,method_id,args):
    editor.check()
    obj,material=receiver(editor,ident)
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
    value=function(*args)
    kind=row["result"]
    if kind=="object_ref":
        if value is None:value=""
        else:
            rows,_,_=inventory(editor.doc)
            matches=[ident for ident,(native,_) in zip(editor.object_order,rows) if native==value]
            if len(matches)!=1:raise Rejected("SDK result outside scoped document")
            value=editor.oid(matches[0])
    elif kind in ("vector","matrix"):
        value=vec(value) if kind=="vector" else list(matrix(value))
        if len(value)!=(3 if kind=="vector" else 12) or any(not math.isfinite(v) for v in value):
            raise RuntimeError("SDK reader nonfinite result")
    elif kind=="boolean":
        if type(value) is not bool:raise RuntimeError("SDK reader result type")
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
    for kind,value in zip(row["arguments"],values):
        if kind=="integer":
            if type(value) is not int or not 0<=value<=1_000_000:raise Rejected("SDK writer index")
            native.append(value);canonical.append(value)
        elif kind=="vector":
            if (type(value) is not list or len(value)!=3 or any(type(v) not in (int,float) or
                not math.isfinite(v) or not row["bounds"][0]<=v<=row["bounds"][1] for v in value)):
                raise Rejected("SDK writer vector bounds")
            native.append(editor.c4d.Vector(*value));canonical.append(value)
        elif kind=="text":
            if type(value) is not str or not 1<=len(value)<=256 or "\0" in value:raise Rejected("SDK writer text")
            native.append(value);canonical.append(value)
        else:raise Rejected("unsupported SDK writer argument")
    base={"object_id":args["receiver_id"]}
    if row["guard"]=="point_index":
        count=obj.GetPointCount()
        if type(count) is not int or not 0<=count<=1_000_000 or not 0<=values[0]<count:
            raise Rejected("SDK writer point index")
        base["index"]=values[0]
    function=getattr(obj,row["method"],None)
    if not callable(function):raise Rejected("SDK writer unavailable")
    reader=row["readback"];before=editor._read(reader,base)
    desired={**before,row["field"]:canonical[-1]}
    def mutate():
        function(*native)
        if row["guard"]=="point_index":obj.Message(editor.c4d.MSG_UPDATE)
    return reader,base,before,desired,mutate
