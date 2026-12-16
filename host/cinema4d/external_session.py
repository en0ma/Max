"""External document scope through the same four MCP tools and OB03 transport."""
import math
import re
from capability_registry.external import rows
from host.cinema4d.native_wire import ResourceArgument,text_bytes
from host.cinema4d.native_checkpoints import digest
from capability_registry.scene_catalog import SCENE_LIMIT
from host.cinema4d.contextual_session import DOCUMENT

ARG={"text":{"type":"string","maxLength":94,"pattern":"^[ -~]*$"},"true":{"type":"boolean","const":True},
     "vector":{"type":"array","items":{"type":"number","minimum":-1e7,"maximum":1e7},"minItems":3,"maxItems":3},
     "seconds":{"type":"number","minimum":0,"maximum":3600},
     "real":{"type":"number","minimum":-1e9,"maximum":1e9},"index":{"type":"integer","minimum":0,"maximum":511},
     "port_dir":{"type":"integer","enum":[0,1],"description":"0=input, 1=output"},
     "graph_ref":{"type":"string"},"wire_mode":{"type":"integer","const":0,"description":"SDK default value wire"},
     "false":{"type":"boolean","const":False},"null":{"type":"null"},
     "evaluation_flags":{"type":"integer","enum":[0,1],"description":"0=NONE, 1=INTERNALRENDERER"},
     "sdk_id":{"type":"string","minLength":1,"maxLength":94,"pattern":"^[A-Za-z0-9._@-]+$"},
     "asset_index":{"type":"integer","minimum":0,"maximum":65535}}
RESULT={"optional_text":{"type":["string","null"]},"text":{"type":"string"},"int32":{"type":"integer"},"resource":{"type":["string","null"]},
        "void":{"type":"null"},"vector":{"type":"array","items":{"type":"number"},"minItems":3,"maxItems":3},
        "seconds":{"type":"number"},"real":{"type":"number"},"bool":{"type":"boolean"}}

class ExternalSession:
    def __init__(self,worker):
        self.worker=worker;self.scene=self;self.namespace=worker.namespace
        self.closed=False;self.evaluated=False;self.rows={}
        for row in rows():
            if (row["method"]=="get_graph" or row["method"].startswith("graph_")) and not getattr(worker,"graph_available",False):continue
            receiver={"type":"string","const":self.namespace+":document"} if row["receiver"]=="document" else {
                "type":"string","pattern":"^"+self.namespace+r":e[1-9][0-9]{0,3}$"}
            if row["receiver"] in ("graph","graph_node"):receiver={"type":"string","pattern":"^"+self.namespace+r":g[0-9]{10}$"}
            args=[ARG[a] for a in row["arguments"]]
            row["input_schema"]={"type":"object","properties":{"receiver_id":receiver,
                "arguments":{"type":"array","prefixItems":args,"items":False,"minItems":len(args),"maxItems":len(args)}},
                "required":["receiver_id","arguments"],"additionalProperties":False}
            row["output_schema"]={"type":"object","properties":{"value":RESULT[row["result_type"]]},
                "required":["value"],"additionalProperties":False}
            if row["method"] in ("save_copy","polygonize"):
                row["output_schema"]["properties"]["artifact"]={"type":"object","properties":{
                    "path":{"type":"string"},"sha256":{"type":"string"}},"required":["path","sha256"],"additionalProperties":False}
                row["output_schema"]["required"].append("artifact")
                row["verification_scope"]="element names, types, hierarchy, local transforms, document time, FPS and edited graph port defaults/connections; not full scene equivalence"
                row["terminal"]=True
            if row["method"]=="polygonize":
                row["verification_scope"]="static polygonized copy: polygon points/indices, hierarchy, transforms and names; not live solver state"
                row["result_projection"]="artifact receipt for a native-owned polygonized document, not a pointer"
            if row["method"]=="evaluate":row["execution_constraint"]="start at frame 0, advance sequentially; at most frame 240; authored save disabled after evaluation"
            if row["method"]=="graph_asset_at":row["result_projection"]="asset ID at zero-based native callback index; null at end"
            if row["method"]=="graph_add_child":row["execution_constraint"]="supported asset ID, explicit child ID, null for empty native DataDictionary; all prior graph leases expire"
            if row["method"]=="graph_child_at":row["result_projection"]="zero-based child selected by native callback; null at end"
            if row["method"] in ("graph_set_real","graph_connect","graph_add_child"):row["transaction"]="native begin/commit; readback; leases expire"
            if row["method"]=="graph_wires":row["result_projection"]="SDK value wire mode, not the full Wires struct"
            self.rows[row["id"]]=row
    @property
    def seq(self):return self.worker.sequence
    def reserve(self,count):
        if self.closed or not 1<=count<=8 or self.seq+count>=SCENE_LIMIT:raise ValueError("external document sequence unavailable")
    def receiver(self,row,value):
        if type(value) is not str:raise ValueError("invalid external receiver")
        if row["receiver"]=="document":
            if value==self.namespace+":document":return DOCUMENT
        elif row["receiver"] in ("graph","graph_node"):
            if re.fullmatch(self.namespace+r":g[0-9]{10}",value):
                n=int(value.split(":g")[1])
                if 0x80000000<n<=0xffffffff:return n
        elif re.fullmatch(self.namespace+r":e[1-9][0-9]{0,3}",value):
            n=int(value.split(":e")[1])
            if 1<=n<=1024:return n
        raise ValueError("foreign external receiver")
    def prepare(self,ident,args):
        row=self.rows.get(ident)
        if self.closed or row is None or type(args) is not dict or set(args)!={"receiver_id","arguments"}:raise ValueError("external call fields")
        self.receiver(row,args["receiver_id"])
        if self.evaluated and row["method"] in ("save_copy","set_name","set_pos","set_rot","set_scale","graph_set_real","graph_connect","graph_create_empty","graph_add_child"):
            raise ValueError("evaluated document cannot be saved as authored state")
        if row["method"]=="polygonize" and not self.evaluated:raise ValueError("evaluation required before polygonized export")
        values=args["arguments"]
        if type(values) is not list or len(values)!=len(row["arguments"]):raise ValueError("external argument arity")
        for k,v in zip(row["arguments"],values):
            if k=="text":text_bytes(v);valid=True
            elif k=="sdk_id":valid=type(v) is str and len(v)<=94 and re.fullmatch(r"[A-Za-z0-9._@-]+",v) is not None
            elif k=="asset_index":valid=type(v) is int and 0<=v<65536
            elif k=="true":valid=v is True
            elif k=="false":valid=v is False
            elif k=="null":valid=v is None
            elif k=="evaluation_flags":valid=type(v) is int and v in (0,1)
            elif k=="wire_mode":valid=type(v) is int and v==0
            elif k=="graph_ref":self.receiver({"receiver":"graph_node"},v);valid=True
            elif k=="seconds":valid=type(v) in (int,float) and 0<=v<=3600 and math.isfinite(v)
            elif k=="real":valid=type(v) in (int,float) and abs(v)<=1e9 and math.isfinite(v)
            elif k=="index":valid=type(v) is int and 0<=v<512
            elif k=="port_dir":valid=type(v) is int and v in (0,1)
            else:valid=type(v) is list and len(v)==3 and all(type(x) in (int,float) and abs(x)<=1e7 and math.isfinite(x) for x in v)
            if not valid:raise ValueError("external argument codec")
        return ident,args
    def invoke(self,ident,args):
        ident,args=self.prepare(ident,args);row=self.rows[ident]
        values=[float(v) if k in ("seconds","real") else ResourceArgument(self.receiver({"receiver":"graph_node"},v)) if k=="graph_ref" else v for k,v in zip(row["arguments"],args["arguments"])]
        status,result=self.worker.exchange_contextual(ident,self.receiver(row,args["receiver_id"]),values)
        if status!="verified":return {"status":status}
        codec=row["result_type"]
        if codec in ("void","optional_text") and not result:value=None
        elif codec=="vector" and len(result)==3 and all(type(v) is float for v in result):value=result
        elif len(result)==1:
            value=result[0]
            if codec=="resource":
                if type(value) is not ResourceArgument or not (0<=value.id<=1024 or 0x80000000<value.id<=0xffffffff):raise RuntimeError("external resource receipt")
                value=(self.namespace+(":g" if value.id>0x80000000 else ":e")+str(value.id)) if value.id else None
            elif type(value) is not {"text":str,"optional_text":str,"int32":int,"seconds":float,"real":float,"bool":bool}[codec]:raise RuntimeError("external result codec")
        else:raise RuntimeError("external result arity")
        out={"value":value}
        if row["method"]=="evaluate":
            if value is not True:raise RuntimeError("native evaluation receipt")
            self.evaluated=True
        if row["method"] in ("save_copy","polygonize"):
            if value is not True:raise RuntimeError("external save receipt")
            path=self.worker.directory/("external-evaluated.c4d" if row["method"]=="polygonize" else "external-result.c4d")
            out["artifact"]={"path":str(path),"sha256":digest(path,512*1024*1024)}
            self.worker.scene=out["artifact"];self.closed=True
        return {"status":"verified","result":out}
