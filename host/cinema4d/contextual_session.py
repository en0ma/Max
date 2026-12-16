"""Owner-scoped native contextual calls through the existing MCP discovery branch."""
import math
import re
from capability_registry.contextual import rows
from host.cinema4d.native_wire import ResourceArgument
from capability_registry.scene_catalog import SCENE_LIMIT

DOCUMENT=0x7fffffff
ARG_SCHEMA={"seconds":{"type":"number","minimum":0,"maximum":3600},"bool":{"type":"boolean"},
            "null":{"type":"null"},"none_flags":{"type":"integer","const":0}}
RESULT_SCHEMA={"seconds":{"type":"number"},"bool":{"type":"boolean"},"int32":{"type":"integer"},
               "resource":{"type":["string","null"]},"void":{"type":"null"}}

class ContextualSession:
    def __init__(self,worker):
        self.worker=worker;self.namespace=worker.namespace;self.scene=self
        self.discovery_writes_uncheckpointed=False
        self.rows={}
        for row in rows():
            receiver={"type":"string"}
            if row["receiver"]=="document":receiver["const"]=self.namespace+":document"
            elif row["receiver"]=="object":receiver["pattern"]="^"+self.namespace+r":[1-9][0-9]{0,3}$"
            else:receiver["pattern"]="^(?:"+self.namespace+r":[1-9][0-9]{0,3}|"+worker.nonce+r":r[0-9]{10})$"
            args=[ARG_SCHEMA[a] for a in row["arguments"]]
            row["input_schema"]={"type":"object","properties":{"receiver_id":receiver,"arguments":{"type":"array",
                "prefixItems":args,"items":False,"minItems":len(args),"maxItems":len(args)}},
                "required":["receiver_id","arguments"],"additionalProperties":False}
            row["output_schema"]={"type":"object","properties":{"value":RESULT_SCHEMA[row["result_type"]]},
                                  "required":["value"],"additionalProperties":False}
            # Only authored timeline time is included in the current checkpoint
            # observer. Evaluation can alter unobserved state: block saving it.
            row["checkpoint_observed"]="::SetTime(" in row["signature"]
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
            else:valid=type(value) is int and value==0
            if not valid:raise ValueError("contextual argument codec")
        return ident,args
    def invoke(self,ident,args):
        ident,args=self.prepare(ident,args)
        row=self.rows[ident]
        values=[float(v) if k=="seconds" else v for k,v in zip(row["arguments"],args["arguments"])]
        status,result=self.worker.exchange_contextual(ident,self.receiver(row,args["receiver_id"]),values)
        if status!="verified":return {"status":status}
        codec=row["result_type"]
        if codec=="void" and not result:value=None
        elif len(result)!=1:raise RuntimeError("contextual result arity")
        else:
            value=result[0]
            if codec=="resource":
                if type(value) is not ResourceArgument or not (value.id==0 or 0x80000000<value.id<=0xffffffff):
                    raise RuntimeError("contextual lease result")
                value=self.worker.nonce+":r"+str(value.id) if value.id else None
            elif type(value) is not {"seconds":float,"bool":bool,"int32":int}[codec]:
                raise RuntimeError("contextual result codec")
        if row["effect"]=="write" and not row["checkpoint_observed"]:self.discovery_writes_uncheckpointed=True
        return {"status":"verified","result":{"value":value}}
