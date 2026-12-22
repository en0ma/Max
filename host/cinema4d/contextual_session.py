"""Owner-scoped native contextual calls through the existing MCP discovery branch."""
import math
import re
from capability_registry.contextual import rows
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.scene_catalog import SCENE_LIMIT

DOCUMENT=0x7fffffff
ROOT=0x7ffffffe
ARG_SCHEMA={"seconds":{"type":"number","minimum":0,"maximum":3600},"bool":{"type":"boolean"},
            "null":{"type":"null"},"none_flags":{"type":"integer","const":0},
            "int32":{"type":"integer","minimum":1,"maximum":2147483647},
            "owned_object":{"type":"string"},"object_ref":{"type":"string"},"owned_material":{"type":"string"},
            "false":{"type":"boolean","const":False},"linear":{"type":"integer","const":0,"description":"reviewed linear spline interpolation"}}
RESULT_SCHEMA={"seconds":{"type":"number"},"bool":{"type":"boolean"},"int32":{"type":"integer"},
               "resource":{"type":["string","null"]},"material_resource":{"type":"string"},"void":{"type":"null"}}

class ContextualSession:
    def __init__(self,worker):
        self.worker=worker;self.namespace=worker.namespace;self.scene=self
        self.discovery_writes_uncheckpointed=False
        self.rows={}
        for row in rows():
            receiver={"type":"string"}
            if row["receiver"]=="document":receiver["const"]=self.namespace+":document"
            elif row["receiver"]=="object":receiver["pattern"]="^"+self.namespace+r":[1-9][0-9]{0,3}$"
            else:receiver["pattern"]="^(?:"+self.namespace+r":(?:root|m?[1-9][0-9]{0,3})|"+worker.nonce+r":r[0-9]{10})$"
            args=[ARG_SCHEMA[a] for a in row["arguments"]]
            row["input_schema"]={"type":"object","properties":{"receiver_id":receiver,"arguments":{"type":"array",
                "prefixItems":args,"items":False,"minItems":len(args),"maxItems":len(args)}},
                "required":["receiver_id","arguments"],"additionalProperties":False}
            row["output_schema"]={"type":"object","properties":{"value":RESULT_SCHEMA[row["result_type"]]},
                                  "required":["value"],"additionalProperties":False}
            # Only authored timeline time is included in the current checkpoint
            # observer. Evaluation can alter unobserved state: block saving it.
            row["checkpoint_observed"]=any("::"+method+"(" in row["signature"] for method in ("SetTime","Alloc","InsertObject","InsertMaterial"))
            if any("::"+m+"(" in row["signature"] for m in ("InsertObject","InsertMaterial")):
                row["ownership_transfer_receipt"]=True
                row["native_return"]="void"
            if "::Alloc(" in row["signature"]:row["ownership"]="detached_until_transfer_or_invalidation"
            self.rows[row["id"]]=row
    @property
    def seq(self):return self.worker.sequence
    def reserve(self,count):
        if not 1<=count<=8 or self.seq+count>=SCENE_LIMIT:raise ValueError("contextual sequence budget")
    def receiver(self,row,value):
        if type(value) is not str:raise ValueError("invalid contextual receiver")
        if row["receiver"]=="document":
            if value!=self.namespace+":document":raise ValueError("foreign document")
            return DOCUMENT
        if row["receiver"]=="object_or_lease" and value==self.namespace+":root":return ROOT
        if row["receiver"]=="object_or_lease" and re.fullmatch(self.namespace+r":m[1-9][0-9]{0,3}",value):
            ident=int(value.split(":m")[1])
            if ident<=SCENE_LIMIT:return ident
        if re.fullmatch(self.namespace+r":[1-9][0-9]{0,3}",value):
            ident=int(value.split(":")[1])
            if ident<=SCENE_LIMIT:return ident
        if row["receiver"]=="object_or_lease" and re.fullmatch(self.worker.nonce+r":r[0-9]{10}",value):
            ident=int(value.split(":r")[1])
            if 0x80000000<ident<=0xffffffff:return ident
        raise ValueError("foreign or invalid contextual receiver")
    def prepare(self,ident,args):
        row=self.rows.get(ident)
        if row is None or type(args) is not dict or set(args)!={"receiver_id","arguments"}:raise ValueError("contextual call fields")
        self.receiver(row,args["receiver_id"])
        values=args["arguments"]
        if type(values) is not list or len(values)!=len(row["arguments"]):raise ValueError("contextual arity")
        for kind,value in zip(row["arguments"],values):
            if kind=="seconds":
                valid=type(value) in (int,float) and 0<=value<=3600 and math.isfinite(value)
            elif kind=="bool":valid=type(value) is bool
            elif kind=="null":valid=value is None
            elif kind=="false":valid=value is False
            elif kind=="linear":valid=type(value) is int and value==0
            elif kind=="int32":valid=type(value) is int and 1<=value<=2147483647
            elif kind in ("owned_object","owned_material","object_ref"):
                resource=self.receiver({"receiver":"object_or_lease"},value)
                valid=resource>0x80000000 if kind!="object_ref" else resource<=ROOT and not value.startswith(self.namespace+":m")
            else:valid=type(value) is int and value==0
            if not valid:raise ValueError("contextual argument codec")
        return ident,args
    def invoke(self,ident,args):
        ident,args=self.prepare(ident,args)
        row=self.rows[ident]
        values=[float(v) if k=="seconds" else ResourceArgument(self.receiver({"receiver":"object_or_lease"},v))
                if k in ("owned_object","owned_material","object_ref") else v for k,v in zip(row["arguments"],args["arguments"])]
        status,result=self.worker.exchange_contextual(ident,self.receiver(row,args["receiver_id"]),values)
        if status!="verified":return {"status":status}
        codec=row["result_type"]
        if codec=="void" and not result:value=None
        elif len(result)!=1:raise RuntimeError("contextual result arity")
        else:
            value=result[0]
            if codec=="material_resource":
                if type(value) is not ResourceArgument or not 1<=value.id<=SCENE_LIMIT:raise RuntimeError("material transfer receipt")
                value=self.namespace+":m"+str(value.id)
            elif codec=="resource":
                if type(value) is not ResourceArgument or not (0<=value.id<=SCENE_LIMIT or value.id==ROOT or 0x80000000<value.id<=0xffffffff):
                    raise RuntimeError("contextual resource result")
                value=(None if value.id==0 else self.namespace+":root" if value.id==ROOT else
                       self.namespace+":"+str(value.id) if value.id<=SCENE_LIMIT else self.worker.nonce+":r"+str(value.id))
            elif type(value) is not {"seconds":float,"bool":bool,"int32":int}[codec]:
                raise RuntimeError("contextual result codec")
        if row["effect"]=="write" and not row["checkpoint_observed"]:self.discovery_writes_uncheckpointed=True
        return {"status":"verified","result":{"value":value}}
