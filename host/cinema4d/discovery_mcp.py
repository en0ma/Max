"""Four generic MCP tools for an explicitly installed native discovery session.

Only the trusted local owner may register this interface on an authenticated
server. No request can install reviews, select a binary, or supply permissions.
"""
from copy import deepcopy
from threading import get_ident

def value_schema(kind,limits):
    if kind=="managed_resource":
        return {"oneOf":[{"type":"null"},{"type":"string","pattern":"^[a-f0-9]{32}:[1-9][0-9]{0,9}$"}]}
    if kind in ("std::int64_t","omni::native_call::Int64Value"):
        return {"type":"string","pattern":"^(?:0|-?[1-9][0-9]{0,18})$",
                "description":"Exact signed 64-bit decimal integer, inclusive bounds "+limits[0]+" to "+limits[1]}
    if kind in ("bool","std::uint8_t"):
        return {"type":"boolean","enum":[v for v in (False,True) if limits[0]<=v<=limits[1]]}
    return {"type":"integer" if kind=="std::int32_t" else "number","minimum":limits[0],"maximum":limits[1]}

def schemas(row):
    if row.get("contextual"):return row["input_schema"],row["output_schema"]
    fields=[]
    for kind,limits in zip(row["arguments"],row["argument_bounds"]):
        field=value_schema(kind,limits)
        if kind=="float":field["description"]="Finite number exactly representable as SDK Float32. Lossy conversion is rejected."
        if kind.endswith(("VectorValue","MatrixValue")):
            count=3 if kind.endswith("VectorValue") else 12
            field={"type":"array","items":field,"minItems":count,"maxItems":count}
        fields.append(field)
    buffer=row["result_type"] in ("real_buffer","index_buffer")
    output=value_schema(("double" if row["result_type"]=="real_buffer" else "std::int32_t") if buffer else row["result_type"],row["result_bounds"])
    external=row.get("document_scope")=="external"
    prefix="e" if external else "m?" if row.get("receiver") in ("BaseMaterial","BaseList2D") else ""
    if row.get("result_type")=="managed_resource" and external:
        output={"oneOf":[{"type":"null"},{"type":"string","pattern":"^[a-f0-9]{32}:e[1-9][0-9]{0,3}$"}]}
    elif row.get("result_type")=="managed_resource" and row.get("target")=="BaseMaterial":
        output={"oneOf":[{"type":"null"},{"type":"string","pattern":"^[a-f0-9]{32}:m[1-9][0-9]{0,9}$"}]}
    minimum=row["argument_bounds"][1][0]*row["components"] if buffer else row["components"]
    maximum=row["argument_bounds"][1][1]*row["components"] if buffer else row["components"]
    return ({"type":"object","properties":{"receiver_id":{"type":"string","pattern":"^[a-f0-9]{32}:"+prefix+"[1-9][0-9]{0,9}$"},
        "arguments":{"type":"array","prefixItems":fields,"items":False,"minItems":len(fields),"maxItems":len(fields)}},
        "required":["receiver_id","arguments"],"additionalProperties":False},
        {"type":"object","properties":{"value":{"type":"array","items":output,"minItems":minimum,"maxItems":maximum}},
        "required":["value"],"additionalProperties":False})

def register(server,session):
    def check():
        if get_ident()!=session.owner or session.closed or session.scene.closed:
            raise RuntimeError("discovery session unavailable")
    @server.tool()
    def search_capabilities(query:str="")->dict:
        """Search installed and permitted native SDK signatures."""
        check()
        if len(query)>128:raise ValueError("query too long")
        return {"capabilities":[deepcopy(row) for row in session.rows.values() if query==row["id"] or
                all(w in row["signature"].casefold() for w in query.casefold().split())]}
    @server.tool()
    def describe_capability(capability_id:str)->dict:
        """Describe a native signature and exact typed arguments/results."""
        check()
        row=session.rows.get(capability_id)
        if row is None:raise ValueError("unknown native signature")
        inputs,outputs=schemas(row)
        return {"capability":deepcopy(row),"input_schema":inputs,"output_schema":outputs}
    @server.tool()
    def invoke_capability(capability_id:str,arguments:dict)->dict:
        """Invoke the native signature, not a nested SDK method selector."""
        check();session.reserve(1)
        ident,args=session.prepare(capability_id,arguments)
        result=session.invoke(ident,args["receiver_id"],args["arguments"])
        if result["status"]!="verified":raise RuntimeError("native invocation "+result["status"])
        return {"capability_id":ident,"result":result["result"]}
    @server.tool()
    def invoke_batch(calls:list[dict])->dict:
        """Preflight all read calls and stop at the first failed observation."""
        check();session.reserve(len(calls))
        prepared=[]
        for call in calls:
            if type(call) is not dict or set(call)!={"capability_id","arguments"}:raise ValueError("invalid batch item")
            prepared.append(session.prepare(call["capability_id"],call["arguments"]))
        outcomes=[];failed=False
        for ident,args in prepared:
            if failed:
                outcomes.append({"capability_id":ident,"status":"not_executed"});continue
            result=session.invoke(ident,args["receiver_id"],args["arguments"])
            status=result["status"]
            outcome={"capability_id":ident,"status":status}
            if status=="verified":outcome["result"]=result["result"]
            else:failed=True
            outcomes.append(outcome)
        return {"completed":not failed,"outcomes":outcomes}
