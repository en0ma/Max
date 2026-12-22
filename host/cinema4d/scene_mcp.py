"""Generic MCP scene capability interface; no per-operation MCP endpoints."""
import base64
import json
import struct
import secrets
import sys
from pathlib import Path
import runpy
from typing import Annotated, Literal
from pydantic import BaseModel, Field, ConfigDict, create_model, TypeAdapter
from mcp.types import CallToolResult, TextContent, ImageContent

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
ROOT=str(Path(__file__).resolve().parents[2])
if ROOT not in sys.path: sys.path.insert(0,ROOT)
from capability_registry.scene_catalog import lab_catalog, contracts, vector_codec, SCALAR_PARAMETERS, OBJECT_KINDS, TRANSACTION_WRITES, TRANSACTION_READS, parameter_names, BOOLEAN_PARAMETERS
from capability_registry.scene_schema import compile_models
from capability_registry.genome import generated_routes
from capability_registry.composition import composition_catalog, expand, collect, resolve, ResultRef, should_execute
from host.cinema4d.preview import MAX_PNG_BYTES, png_bytes_receipt

TOOLS={row["name"] for row in contracts()+composition_catalog(contracts())}
GENERIC={"search_capabilities","describe_capability","invoke_capability","invoke_batch"}
KINDS=OBJECT_KINDS

class CatalogResult(BaseModel):
    capabilities:list[dict]
class DescriptionResult(BaseModel):
    capability:dict
    input_schema:dict
    output_schema:dict
class InvocationResult(BaseModel):
    capability_id:str
    result:dict
class BatchItem(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    capability_id:str
    arguments:dict
class BatchResult(BaseModel):
    completed:bool
    outcomes:list[dict]

class Rejected(ValueError):
    """Native explicitly rejected before mutation; session remains usable."""

def transaction_after(active,op):
    """Predict the next transaction state without issuing a native request."""
    if (op==33 and active) or (op in (34,35) and not active) or (active and op not in TRANSACTION_WRITES|TRANSACTION_READS|{34,35}):
        raise Rejected("invalid transaction operation")
    return True if op==33 else False if op in (34,35) else active

def register(server,session,manifest=None,*,start_sequence=0,namespace=None,discovery=None,enabled_opcodes=None,runtime_inventory=None):
    if type(start_sequence) is not int or not 0<=start_sequence<RPC["SCENE_MAX"]:
        raise ValueError("invalid starting sequence")
    rows=lab_catalog(manifest)
    generated_routes(rows)
    compositions=composition_catalog(rows)
    if enabled_opcodes is not None:
        if not set(enabled_opcodes)<={r["opcode"] for r in rows}:raise ValueError("unknown native operation")
        rows=[r for r in rows if r["opcode"] in enabled_opcodes]
        allowed={r["id"] for r in rows}
        compositions=[r for r in compositions if all(s["capability_id"] in allowed for s in r["steps"])]
    rows=rows+compositions
    by_id={row["id"]:row for row in rows}
    models={ident:compile_models(row) for ident,row in by_id.items()}
    namespace=namespace or secrets.token_hex(16)
    if len(namespace)!=32 or any(c not in "0123456789abcdef" for c in namespace):
        raise ValueError("invalid session namespace")
    discovered={} if discovery is None else discovery.rows
    # Index only reviewed symbols. Description observations never add a route.
    def search_text(row):
        names=[row["signature"],row.get("method",""),*row.get("native_symbols",[])]
        for command,policy in row.get("native_command_policies",{}).items():
            names.append(command)
            names.extend(setting[0] for setting in policy["settings"])
        for choices in row.get("native_enum_choices",{}).values():names.extend(choices)
        return " ".join(names).casefold()
    discovered_text={key:search_text(row) for key,row in discovered.items()}
    observed={} if runtime_inventory is None else runtime_inventory["rows"]
    if set(observed)&(set(by_id)|set(discovered)):raise ValueError("runtime observation identity collision")
    if set(discovered)&set(by_id):raise ValueError("duplicate installed native identity")
    if discovery is not None:
        if discovery.namespace!=namespace or discovery.scene.seq!=start_sequence or not callable(getattr(session,"invoke_discovery",None)):
            raise ValueError("discovery binding context mismatch")
        from host.cinema4d.discovery_mcp import schemas as discovered_schemas
    sequence=start_sequence
    closed=False
    transaction=False
    # Batch and single invocations share the same serialized transport.
    def opaque(i): return namespace+":"+str(i) if i else ""
    def local(value):
        if not isinstance(value,str) or not value.startswith(namespace+":"):
            raise ValueError("foreign scene identity")
        n=value[len(namespace)+1:]
        if not n.isascii() or not n.isdecimal() or len(n)>len(str(RPC["SCENE_MAX"])) or not 1<=int(n)<=RPC["SCENE_MAX"] or str(int(n))!=n:
            raise ValueError("invalid object identity")
        return int(n)
    def material_id(i): return namespace+":m"+str(i)
    def local_material(value):
        if not isinstance(value,str) or not value.startswith(namespace+":m"): raise ValueError("foreign material identity")
        return local(namespace+":"+value[len(namespace)+2:])
    def prepare_native(capability_id,arguments):
        row=by_id.get(capability_id)
        if row is None: raise ValueError("unknown capability")
        args=models[capability_id][0].model_validate(arguments,strict=True).model_dump()
        if "opcode" not in row: raise ValueError("nested composition forbidden")
        op=row["opcode"]
        # Encode the reviewed field types into the existing native fixed frame.
        if "native_numeric_read" in row:
            selector=SCALAR_PARAMETERS[args["parameter"]]["selector"] if "parameter" in args else args.get("frame",0)
            frame=(local(args["object_id"]) if "object_id" in args else 0,selector,0,0)
        elif "native_scalar_read" in row:
            frame=(local(args["object_id"]) if "object_id" in args else 0,0,0,0)
        elif op==4:
            frame=(KINDS[args["kind"]],local(args["parent_id"]) if args["parent_id"] else 0,0,0)
        elif op in (10,33,34,35,53): frame=(0,0,0,0)
        elif op==36: frame=(local(args["object_id"]),args["width"],args["height"],0)
        elif op in (31,32):
            p=SCALAR_PARAMETERS[args["parameter"]]
            if op==31 and not p["minimum"]<=args["value"]<=p["maximum"]: raise ValueError("keyframe value out of bounds")
            frame=(local(args["object_id"]),p["selector"],args["frame"],args.get("value",0))
        elif op==26: frame=(0,*args["rgb_permille"])
        elif op in (27,28): frame=(local_material(args["material_id"]),*args.get("rgb_permille",[0,0,0]))
        elif op in (29,50): frame=(local(args["object_id"]),local_material(args["material_id"]),0,0)
        elif op==49: frame=(local_material(args["material_id"]),0,0,0)
        elif op==16: frame=(local(args["object_id"]),args["expected_count"],0,0)
        elif op in (19,20):
            parent=local(args["parent_id"]) if args["parent_id"] else 0
            points,faces=args["points"],args.get("faces",0)
            if op==19 and not 1<=faces<=points-2: raise ValueError("invalid mesh face count")
            frame=(parent,points,faces,0)
        elif op in (21,22,23,24):
            values=tuple(v+10000 for v in args["position"]) if op==21 else tuple(args["vertices"]) if op==23 else (0,0,0)
            if op==23 and len(set(values))!=3: raise ValueError("duplicate triangle index")
            frame=(local(args["object_id"]),*values,args["index"])
        elif op in (51,52):
            p=BOOLEAN_PARAMETERS[args["parameter"]]
            frame=(local(args["object_id"]),p["selector"],int(args.get("value",False)),0)
        elif op in (17,18):
            p=SCALAR_PARAMETERS[args["parameter"]]
            if op==17 and not p["minimum"]<=args["value"]<=p["maximum"]: raise ValueError("parameter value out of bounds")
            frame=(local(args["object_id"]),p["selector"],args.get("value",0),0)
        else:
            ident=local(args["object_id"])
            codec=vector_codec(row)
            values=tuple(v+codec[1]["bias"] for v in args[codec[0]]) if codec and codec[0] in args else (0,0,0)
            frame=(ident,*values)
        return row,frame

    def prepare(capability_id,arguments):
        if capability_id in discovered:
            if transaction:raise Rejected("discovery reads require no active transaction")
            _,args=discovery.prepare(capability_id,arguments)
            return discovered[capability_id],[(discovered[capability_id],None,None,args,[])]
        row=by_id.get(capability_id)
        if row is None: raise ValueError("unknown capability")
        if row.get("execution_strategy")!="composition":
            native,frame=prepare_native(capability_id,arguments)
            return row,[(native,frame,None,None,[])]
        args=models[capability_id][0].model_validate(arguments,strict=True).model_dump()
        prepared=[]
        for member,values in expand(row,args):
            native=by_id[member["capability_id"]]
            if any(isinstance(v,ResultRef) for v in values.values()):
                # Independently validate static fields and scoped identities
                # before any side effect. Dependent fields are checked when
                # actual verified producer results are available.
                fields=models[native["id"]][0].model_fields
                for field,v in values.items():
                    if isinstance(v,ResultRef): continue
                    TypeAdapter(fields[field].rebuild_annotation()).validate_python(v,strict=True)
                    kind=native["input_types"][field]
                    if kind=="object_id" or (kind=="root_or_object_id" and v): local(v)
                    if kind=="material_id": local_material(v)
                frame=None
            else:
                _,frame=prepare_native(native["id"],values)
            prepared.append((native,frame,member["key"],values,member["runtime_guards"]))
        return row,prepared

    def discovery_frames(row,args):
        count=getattr(discovery,"frame_count",None)
        return count(row["id"],args) if count else 1

    def preflight(prepared):
        """Validate known frames and all expanded transitions/budgets."""
        if closed: raise ValueError("scene closed")
        predicted=transaction
        next_seq=sequence
        flattened=[item for _,steps in prepared for item in steps]
        discovery_count=sum(row["id"] in discovered for row,_,_,_,_ in flattened)
        if discovery_count:discovery.reserve(discovery_count)
        if any(row.get("opcode")==10 or row.get("terminal") for row,_,_,_,_ in flattened[:-1]): raise ValueError("save must be last")
        for outer,steps in prepared:
            if outer.get("requires_transaction") and not predicted:
                raise Rejected("write composition requires active transaction")
            for row,frame,_,values,_ in steps:
                if row["id"] in discovered:
                    if predicted:raise Rejected("discovery read inside predicted transaction")
                    discovery.reserve(1)
                    next_seq+=discovery_frames(row,values)
                    if next_seq+1>RPC["SCENE_MAX"]:raise ValueError("scene request budget reserved for cleanup")
                    continue
                op=row["opcode"]
                if op==10 and discovery is not None and (getattr(discovery.scene,"discovery_writes_uncheckpointed",False) or
                    (getattr(discovery.scene,"discovery_journal",None) is None and
                     any(r["id"] in discovered and r["effect"]=="write" and not r.get("checkpoint_observed",False) for r,_,_,_,_ in flattened))):
                    raise Rejected("discovery writes require independent checkpoint verification")
                predicted=transaction_after(predicted,op)
                next_seq+=1
                if frame is not None: RPC["scene_request"](next_seq,op,*frame)
                reserve=0 if op==10 else 2 if predicted else 1
                if next_seq+reserve>RPC["SCENE_MAX"]:
                    raise ValueError("scene request budget reserved for cleanup")

    def execute_prepared(prepared):
        nonlocal sequence,closed
        row,steps=prepared
        if row["id"] in discovered:
            if closed or transaction:raise Rejected("discovery context unavailable")
            args=steps[0][3]
            try:discovery.prepare(row["id"],args)
            except ValueError as exc:raise Rejected("discovery arguments rejected") from exc
            try:
                expected=sequence+discovery_frames(row,args)
                result=session.invoke_discovery(row["id"],args)
                observed=discovery.scene.seq
                if result["status"]=="verified" and observed==expected:
                    sequence=observed
                    if row.get("terminal"):
                        closed=True;session.close()
                    return result["result"],[]
                if result["status"] in ("invalid_arguments","no_verified_route","unknown_capability") and sequence<=observed<=expected:
                    sequence=observed
                    raise Rejected("discovery rejected")
                raise RuntimeError("discovery execution uncertain")
            except Rejected:raise
            except Exception:
                closed=True;session.close();raise
        results={}
        images=[]
        for native,frame,key,values,guards in steps:
            if not should_execute(guards,results): continue
            if frame is None:
                try:
                    _,frame=prepare_native(native["id"],resolve(values,results))
                    RPC["scene_request"](sequence+1,native["opcode"],*frame)
                except (ValueError,KeyError,TypeError) as exc:
                    raise Rejected("dependent composition argument rejected") from exc
            result,image=execute((native,frame))
            results[key]=result
            if image is not None: images.append(image)
        if row.get("execution_strategy")=="composition":
            result=collect(row,results)
            result=models[row["id"]][1].model_validate(result,strict=True).model_dump()
            return result,images
        return results[None],images

    def tool_result(model,images):
        data=model.model_dump()
        return CallToolResult(structuredContent=data,content=[TextContent(type="text",text=json.dumps(data)),*images])
    def execute(prepared):
        nonlocal sequence,closed,transaction
        row,frame=prepared
        op=row["opcode"]
        if closed: raise ValueError("scene closed")
        next_transaction=transaction_after(transaction,op)
        raw=RPC["scene_request"](sequence+1,op,*frame)
        sequence+=1
        try:
            local=callable(getattr(session,"exchange",None))
            data=None
            if local:
                response,data=session.exchange(raw)
            else:
                if session.sock is None: session.connect()
                session.sock.sendall(raw)
                header=RPC["recv_exact"](session.sock,RPC["RES"].size)
                size=RPC["scene_payload_size"](raw,header)
                payload=RPC["recv_exact"](session.sock,size) if size else b""
                response=header+payload
            status,result=RPC["scene_response"](raw,response)
            if status: raise Rejected("object missing or operation unsupported")
            image=None
            if op in (4,9,19,20):
                i,k,p=result
                if not 1<=i<=RPC["SCENE_MAX"] or not 0<=p<=RPC["SCENE_MAX"] or k not in KINDS.values(): raise RuntimeError("invalid identity readback")
                if op==4 and (k,p)!=(frame[0],frame[1]): raise RuntimeError("create readback mismatch")
                if op==9 and i!=frame[0]: raise RuntimeError("inspect readback mismatch")
                out={"object_id":opaque(i),"kind":next(name for name,v in KINDS.items() if v==k),"parent_id":opaque(p)}
            elif op in (31,32):
                out={"parameter":next(k for k,p in SCALAR_PARAMETERS.items() if p["selector"]==result[0]),"frame":result[1],"value":result[2]}
            elif op==36:
                if not local:
                    size=struct.unpack("<I",RPC["recv_exact"](session.sock,4))[0]
                    if not 1<=size<=MAX_PNG_BYTES: raise ValueError("preview payload bounds")
                    data=RPC["recv_exact"](session.sock,size)
                if not isinstance(data,bytes) or not 1<=len(data)<=MAX_PNG_BYTES: raise ValueError("preview payload bounds")
                png_bytes_receipt(data,result[0],result[1])
                image=ImageContent(type="image",mimeType="image/png",data=base64.b64encode(data).decode("ascii"))
                out={"width":result[0],"height":result[1],"verified":True}
            elif op==53:
                out={"verified":True}
            elif op in (33,34,35):
                transaction=next_transaction
                out={"verified":True}
            elif op in (26,29,30):
                out={"material_id":material_id(result[0])}
            elif op in (23,24):
                out={"vertices":list(result)}
            elif "native_numeric_read" in row:
                meta=row["native_numeric_read"]
                out={meta["field"]:result[0] if meta["count"]==1 else list(result)}
            elif op==48:
                kind,available,writable=result
                out={"kind":next(k for k,v in KINDS.items() if v==kind),
                     "parameters":parameter_names(available),"writable_parameters":parameter_names(writable)}
            elif "native_resource_read" in row:
                out={"object_id":opaque(result[0])}
            elif "native_scalar_read" in row:
                out={row["native_scalar_read"]["field"]:result[0]}
            elif op in (51,52):
                out={"parameter":next(k for k,p in BOOLEAN_PARAMETERS.items() if p["selector"]==result[0]),"value":bool(result[1])}
            elif op in (17,18):
                out={"parameter":next(k for k,p in SCALAR_PARAMETERS.items() if p["selector"]==result[0]),"value":result[1]}
            elif op==16:
                out={"object_id":opaque(result[0]),"deleted_count":result[1],"verified":True}
            elif op in (49,50):
                out={"material_id":material_id(result[0]),"verified":True}
            elif vector_codec(row):
                field,codec=vector_codec(row)
                if field in row["input_types"] and result!=frame[1:4]: raise RuntimeError("vector readback mismatch")
                out={field:[n-codec["bias"] for n in result]}
            else:
                count,_,_=result
                out={"objects":count,"verified":True}
            out=models[row["id"]][1].model_validate(out,strict=True).model_dump()
            if op==10:
                closed=True
                session.close()
            return out,image
        except Rejected:
            raise
        except Exception:
            closed=True
            session.close()
            raise

    @server.tool()
    def search_capabilities(query:str="",include_observed:bool=False)->CatalogResult:
        """Search reviewed capabilities; opt in to non-invocable registered command observations."""
        if len(query)>128: raise ValueError("query too long")
        if query in by_id or query in discovered:
            return CatalogResult(capabilities=[(by_id if query in by_id else discovered)[query]])
        if query in observed:return CatalogResult(capabilities=[observed[query]])
        words=query.casefold().split()
        candidates=[r for r in observed.values() if all(w in (r["name"]+" "+r["description"]+" "+str(r.get("command_id",r.get("public_registry_id","")))).casefold() for w in words)][:50] if include_observed and words else []
        return CatalogResult(capabilities=[r for r in rows if all(w in " ".join([r["name"],r["description"],*r["native_symbols"],*r.get("host_api_symbols",[])]).casefold() for w in words)]+
            [r for key,r in discovered.items() if all(w in discovered_text[key] for w in words)]+candidates)
    @server.tool()
    def describe_capability(capability_id:str)->DescriptionResult:
        """Return capability ID and schema compiled from the reviewed Genome wire contract."""
        if capability_id in observed:
            return DescriptionResult(capability=observed[capability_id],input_schema={"not":{}},output_schema={"not":{}})
        if capability_id in discovered:
            row=discovered[capability_id]
            inputs,outputs=discovered_schemas(row)
            return DescriptionResult(capability=row,input_schema=inputs,output_schema=outputs)
        row=by_id.get(capability_id)
        if row is None: raise ValueError("unknown capability")
        inputs,outputs=models[capability_id]
        return DescriptionResult(capability=row,input_schema=inputs.model_json_schema(),output_schema=outputs.model_json_schema())
    @server.tool()
    def invoke_capability(capability_id:str,arguments:dict)->Annotated[CallToolResult,InvocationResult]:
        """Invoke a reviewed capability by its ID; render results include image content."""
        with session.lock:
            prepared=prepare(capability_id,arguments)
            preflight([prepared])
            result,images=execute_prepared(prepared)
            return tool_result(InvocationResult(capability_id=capability_id,result=result),images)
    @server.tool()
    def invoke_batch(calls:Annotated[list[BatchItem],Field(min_length=1,max_length=8)])->Annotated[CallToolResult,BatchResult]:
        """Prevalidate expanded calls, then execute in order. Stop on failure; a write composition can be partially applied until the caller rolls back its active transaction."""
        with session.lock:
            if not 1<=len(calls)<=8: raise ValueError("batch size")
            prepared=[prepare(c.capability_id,c.arguments) for c in calls]
            preflight(prepared)
            outcomes=[]
            images=[]
            failed=False
            for row,steps in prepared:
                if failed:
                    outcomes.append({"capability_id":row["id"],"status":"not_executed"})
                    continue
                try:
                    result,step_images=execute_prepared((row,steps))
                    images.extend(step_images)
                    outcomes.append({"capability_id":row["id"],"status":"verified","result":result})
                except Rejected:
                    failed=True
                    outcomes.append({"capability_id":row["id"],"status":"rejected"})
                except Exception:
                    failed=True
                    outcomes.append({"capability_id":row["id"],"status":"state_uncertain"})
            return tool_result(BatchResult(completed=not failed,outcomes=outcomes),images)

async def check(session,listed):
    if {tool.name for tool in listed.tools}!=GENERIC: raise ValueError("unexpected scene tool surface")
    ids={}
    async def call(name,**args):
        print("OMNI_CAPABILITY "+name,flush=True)
        r=await session.call_tool("invoke_capability",arguments={"capability_id":ids[name],"arguments":args})
        if r.isError:
            # Emit only fixed diagnostic categories, never the SDK error text.
            details=" ".join(getattr(c,"text","") for c in r.content).lower()
            category=next((label for needle,label in (("object missing or operation unsupported","native_rejection"),("validation error","validation"),("unexpected keyword","unexpected_keyword"),("not defined","name_error"),("has no attribute","attribute_error"),("missing","missing_argument"),("not found","not_found")) if needle in details),"tool_error")
            print("OMNI_TOOL_ERROR "+category,flush=True)
            raise RuntimeError("scene tool failed")
        if not isinstance(r.structuredContent,dict):
            print("OMNI_TOOL_ERROR missing_structured_result",flush=True)
            raise RuntimeError("scene tool result missing")
        if r.structuredContent.get("capability_id")!=ids[name] or not isinstance(r.structuredContent.get("result"),dict): raise ValueError("capability result identity mismatch")
        images=[c for c in r.content if c.type=="image"]
        if name=="render_preview":
            if len(images)!=1 or images[0].mimeType!="image/png": raise ValueError("missing MCP image")
            png_bytes_receipt(base64.b64decode(images[0].data,validate=True),args["width"],args["height"])
        elif images: raise ValueError("unexpected image")
        return r.structuredContent["result"]
    # Explicit root sentinel avoids nullable-union schema differences between SDK versions.
    print("OMNI_STAGE scene_catalog",flush=True)
    result=await session.call_tool("search_capabilities",arguments={"query":""})
    if result.isError or not isinstance(result.structuredContent,dict): raise ValueError("catalog discovery failed")
    observed=result.structuredContent.get("capabilities",[])
    if {row["name"] for row in observed}!=TOOLS or any(row["runtime_enabled"] is not False for row in observed): raise ValueError("unexpected catalog")
    search=await session.call_tool("search_capabilities",arguments={"query":"GetRelPos"})
    if search.isError or {r["name"] for r in search.structuredContent["capabilities"]}!={"get_position","set_position"}: raise ValueError("capability search mismatch")
    for row in observed:
        ids[row["name"]]=row["id"]
        exact=await session.call_tool("search_capabilities",arguments={"query":row["id"]})
        if exact.isError or exact.structuredContent["capabilities"]!=[row]:
            raise ValueError("exact identity discovery mismatch")
        if row.get("execution_strategy")=="generated_cpp":
            from capability_registry.registry import key_for
            sig=row.get("native_setter_signature",row["native_readback_signature"])
            if row["id"]!=key_for(sig): raise ValueError("noncanonical generated identity")
            old_id=key_for("scene.lab.v1:"+row["name"])
            old=await session.call_tool("describe_capability",arguments={"capability_id":old_id})
            if not old.isError: raise ValueError("obsolete semantic alias accepted")
        desc=await session.call_tool("describe_capability",arguments={"capability_id":row["id"]})
        if desc.isError or desc.structuredContent.get("capability")!=row or desc.structuredContent["input_schema"].get("type")!="object" or desc.structuredContent["output_schema"].get("type")!="object": raise ValueError("capability schema mismatch")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":"ob:"+"0"*32,"arguments":{}})
    if not bad.isError: raise ValueError("unknown capability accepted")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["create_object"],"arguments":{"kind":"cube","unexpected":1}})
    if not bad.isError: raise ValueError("extra argument accepted")
    print("OMNI_STAGE scene_create",flush=True)
    for bad_kind in ("unreviewed",None):
        bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["create_object"],"arguments":{"kind":bad_kind,"parent_id":""}})
        if not bad.isError: raise ValueError("unsupported primitive accepted")
    invalid_transaction=await session.call_tool("invoke_batch",arguments={"calls":[
        {"capability_id":ids["create_object"],"arguments":{"kind":"null","parent_id":""}},
        {"capability_id":ids["commit_edit_transaction"],"arguments":{}}]})
    if not invalid_transaction.isError: raise ValueError("invalid transaction batch accepted")
    group=(await call("create_object",kind="null",parent_id=""))["object_id"]
    a=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    b=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    s=(await call("create_object",kind="sphere",parent_id=group))["object_id"]
    if len({group,a,b,s})!=4: raise ValueError("duplicate IDs")
    print("OMNI_STAGE scene_transform",flush=True)
    ax=secrets.randbelow(100)+200
    edits=[("set_position",{"object_id":obj,"position":pos},"position",pos) for obj,pos in ((a,[-ax,100,0]),(b,[ax,150,0]),(s,[0,350,0]))]
    edits.append(("set_position",{"object_id":group,"position":[40,0,0]},"position",[40,0,0]))
    edits += [("set_cube_dimensions",{"object_id":obj,"dimensions":size},"dimensions",size) for obj,size in ((a,[100,200,100]),(b,[150,300,150]))]
    edits += [("set_rotation",{"object_id":b,"rotation_mrad":[200,-300,100]},"rotation_mrad",[200,-300,100]),("set_scale",{"object_id":s,"scale_permille":[1200,1500,800]},"scale_permille",[1200,1500,800])]
    calls=[{"capability_id":ids[name],"arguments":args} for name,args,_,_ in edits]
    invalid=await session.call_tool("invoke_batch",arguments={"calls":[calls[0],{"capability_id":ids["set_position"],"arguments":{"object_id":a,"position":[0,0,10001]}}]})
    if not invalid.isError: raise ValueError("invalid batch accepted")
    batch=await session.call_tool("invoke_batch",arguments={"calls":calls})
    expected=[{"capability_id":ids[name],"status":"verified","result":{field:value}} for name,_,field,value in edits]
    if batch.isError or batch.structuredContent!={"completed":True,"outcomes":expected}: raise ValueError("batch readback mismatch")
    if (await call("inspect_object",object_id=b))!={"object_id":b,"kind":"cube","parent_id":group}: raise ValueError("identity mismatch")
    if (await call("get_position",object_id=a))["position"]!=[-ax,100,0]: raise ValueError("position lost")
    # GetAbsPos includes frozen transforms but remains local to the parent.
    # World-space translation is independently checked via GetMg below.
    if (await call("get_absolute_position",object_id=a))["position"]!=[-ax,100,0]: raise ValueError("absolute local position mismatch")
    if (await call("get_cube_dimensions",object_id=b))["dimensions"]!=[150,300,150]: raise ValueError("size lost")
    if (await call("get_rotation",object_id=b))["rotation_mrad"]!=[200,-300,100]: raise ValueError("rotation lost")
    if (await call("get_scale",object_id=s))["scale_permille"]!=[1200,1500,800]: raise ValueError("scale lost")
    for name,args in (("set_rotation",{"object_id":b,"rotation_mrad":[1001,0,0]}),("set_scale",{"object_id":s,"scale_permille":[0,1000,1000]})):
        bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids[name],"arguments":args})
        if not bad.isError: raise ValueError("invalid transform accepted")
    # Valid session namespace but unallocated slot: must reach native stale rejection.
    stale=a.rsplit(":",1)[0]+":64"
    failed=await session.call_tool("invoke_batch",arguments={"calls":[{"capability_id":ids["inspect_object"],"arguments":{"object_id":stale}},{"capability_id":ids["get_position"],"arguments":{"object_id":a}}]})
    if failed.isError or failed.structuredContent!={"completed":False,"outcomes":[{"capability_id":ids["inspect_object"],"status":"rejected"},{"capability_id":ids["get_position"],"status":"not_executed"}]}: raise ValueError("batch stop mismatch")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["inspect_object"],"arguments":{"object_id":"foreign:1"}})
    if not bad.isError: raise ValueError("invalid identity accepted")
    wrong=await session.call_tool("invoke_capability",arguments={"capability_id":ids["set_cube_dimensions"],"arguments":{"object_id":s,"dimensions":[1,2,3]}})
    if not wrong.isError: raise ValueError("unsupported parameter accepted")
    doomed=(await call("create_object",kind="null",parent_id=group))["object_id"]
    if await call("delete_object",object_id=doomed,expected_count=1)!={"object_id":doomed,"deleted_count":1,"verified":True}: raise ValueError("delete mismatch")
    replacement=(await call("create_object",kind="null",parent_id=group))["object_id"]
    if replacement==doomed: raise ValueError("retired identity reused")
    for name,target in (("inspect_object",doomed),("delete_object",group)):
        bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids[name],"arguments":{"object_id":target,**({"expected_count":1} if name=="delete_object" else {})}})
        if not bad.isError: raise ValueError("stale identity or wrong subtree count accepted")
    if await call("delete_object",object_id=replacement,expected_count=1)!={"object_id":replacement,"deleted_count":1,"verified":True}: raise ValueError("replacement deletion mismatch")
    for parameter,value in (("sphere.radius",75),("sphere.segments",24)):
        args={"object_id":s,"parameter":parameter,"value":value}
        if await call("set_scalar_parameter",**args)!={"parameter":parameter,"value":value}: raise ValueError("scalar write mismatch")
        if await call("get_scalar_parameter",object_id=s,parameter=parameter)!={"parameter":parameter,"value":value}: raise ValueError("scalar read mismatch")
    for target,parameter,value in ((s,"sphere.segments",129),(s,"unknown",1),(b,"sphere.radius",75)):
        bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["set_scalar_parameter"],"arguments":{"object_id":target,"parameter":parameter,"value":value}})
        if not bad.isError: raise ValueError("invalid scalar parameter accepted")
    mesh=(await call("create_mesh",parent_id=group,points=4,faces=2))["object_id"]
    if await call("set_point",object_id=mesh,index=3,position=[30,100,20])!={"position":[30,100,20]}: raise ValueError("mesh point write")
    if await call("get_point",object_id=mesh,index=3)!={"position":[30,100,20]}: raise ValueError("mesh point read")
    if await call("set_triangle",object_id=mesh,index=1,vertices=[1,2,3])!={"vertices":[1,2,3]}: raise ValueError("triangle write")
    if await call("get_triangle",object_id=mesh,index=1)!={"vertices":[1,2,3]}: raise ValueError("triangle read")
    if await call("get_point_count",object_id=mesh)!={"points":4}: raise ValueError("mesh counts")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_point"],"arguments":{"object_id":mesh,"index":4}})
    if not bad.isError: raise ValueError("out of range point")
    extrude=(await call("create_object",kind="extrude",parent_id=group))["object_id"]
    spline=(await call("create_spline",parent_id=extrude,points=3))["object_id"]
    if await call("set_point",object_id=spline,index=2,position=[80,30,0])!={"position":[80,30,0]}: raise ValueError("spline point write")
    if await call("get_point",object_id=spline,index=2)!={"position":[80,30,0]}: raise ValueError("spline point read")
    if await call("get_point_count",object_id=spline)!={"points":3}: raise ValueError("spline counts")
    camera=(await call("create_object",kind="camera",parent_id=group))["object_id"]
    light=(await call("create_object",kind="light",parent_id=group))["object_id"]
    if await call("inspect_object",object_id=spline)!={"object_id":spline,"kind":"spline","parent_id":extrude}: raise ValueError("spline parent")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_point"],"arguments":{"object_id":a,"index":0}})
    if not bad.isError: raise ValueError("wrong geometry type")
    for target,parameter,value in ((camera,"camera.focal_length",50),(light,"light.intensity_permille",750),(extrude,"extrude.offset",120)):
        if await call("set_scalar_parameter",object_id=target,parameter=parameter,value=value)!={"parameter":parameter,"value":value}: raise ValueError("object parameter write")
        if await call("get_scalar_parameter",object_id=target,parameter=parameter)!={"parameter":parameter,"value":value}: raise ValueError("object parameter read")
    material=(await call("create_material",rgb_permille=[1000,0,0]))["material_id"]
    if await call("set_material_color",material_id=material,rgb_permille=[200,600,900])!={"rgb_permille":[200,600,900]}: raise ValueError("material color write")
    if await call("get_material_color",material_id=material)!={"rgb_permille":[200,600,900]}: raise ValueError("material color read")
    if await call("assign_material",object_id=mesh,material_id=material)!={"material_id":material}: raise ValueError("material assignment")
    if await call("get_material_assignment",object_id=mesh)!={"material_id":material}: raise ValueError("material assignment read")
    stale_material=material.rsplit("m",1)[0]+"m64"
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["assign_material"],"arguments":{"object_id":mesh,"material_id":stale_material}})
    if not bad.isError: raise ValueError("stale material accepted")
    bend=(await call("create_object",kind="bend",parent_id=mesh))["object_id"]
    for name in ("set_scalar_parameter","get_scalar_parameter"):
        args={"object_id":bend,"parameter":"bend.strength_mrad"}
        if name.startswith("set"): args["value"]=500
        if await call(name,**args)!={"parameter":"bend.strength_mrad","value":500}: raise ValueError("bend parameter")
    for frame,value in ((0,75),(24,100)):
        args={"object_id":s,"parameter":"sphere.radius","frame":frame}
        if await call("set_scalar_keyframe",**args,value=value)!={"parameter":"sphere.radius","frame":frame,"value":value}: raise ValueError("keyframe write")
        if await call("get_scalar_keyframe",**args)!={"parameter":"sphere.radius","frame":frame,"value":value}: raise ValueError("keyframe read")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_scalar_keyframe"],"arguments":{"object_id":s,"parameter":"sphere.radius","frame":12}})
    if not bad.isError: raise ValueError("missing key accepted")
    await call("begin_edit_transaction")
    edits=[{"capability_id":ids["set_position"],"arguments":{"object_id":a,"position":[100,200,300]}},
           {"capability_id":ids["set_cube_dimensions"],"arguments":{"object_id":b,"dimensions":[200,400,200]}}]
    changed=await session.call_tool("invoke_batch",arguments={"calls":edits})
    if changed.isError or not changed.structuredContent["completed"]: raise ValueError("transaction edits")
    await call("rollback_edit_transaction")
    if await call("get_position",object_id=a)!={"position":[-ax,100,0]}: raise ValueError("undo transform mismatch")
    if await call("get_cube_dimensions",object_id=b)!={"dimensions":[150,300,150]}: raise ValueError("undo size mismatch")
    await call("begin_edit_transaction")
    await call("set_position",object_id=light,position=[0,400,-200])
    await call("commit_edit_transaction")
    if await call("get_position",object_id=light)!={"position":[0,400,-200]}: raise ValueError("commit mismatch")
    await call("begin_edit_transaction")
    temp=(await call("create_object",kind="null",parent_id=group))["object_id"]
    temp_material=(await call("create_material",rgb_permille=[100,200,300]))["material_id"]
    await call("assign_material",object_id=b,material_id=temp_material)
    await call("set_point",object_id=mesh,index=3,position=[42,101,22])
    await call("set_triangle",object_id=mesh,index=1,vertices=[0,2,3])
    await call("set_material_color",material_id=material,rgb_permille=[300,400,500])
    await call("set_scalar_keyframe",object_id=s,parameter="sphere.radius",frame=12,value=90)
    await call("delete_object",object_id=a,expected_count=1)
    await call("rollback_edit_transaction")
    for name,args in (("inspect_object",{"object_id":temp}),("get_material_color",{"material_id":temp_material}),("get_scalar_keyframe",{"object_id":s,"parameter":"sphere.radius","frame":12})):
        bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids[name],"arguments":args})
        if not bad.isError: raise ValueError("rolled back resource remained")
    if (await call("inspect_object",object_id=a))["object_id"]!=a: raise ValueError("rollback did not restore original leaf")
    if await call("get_point",object_id=mesh,index=3)!={"position":[30,100,20]}: raise ValueError("geometry rollback mismatch")
    if await call("get_polygon_count",object_id=mesh)!={"faces":2}: raise ValueError("polygon count mismatch")
    if await call("get_document_fps")!={"fps":24}: raise ValueError("document fps mismatch")
    basis=[1.0,0.0,0.0,0.0,1.0,0.0,0.0,0.0,1.0]
    for name,offset in (("get_global_matrix",[-ax+40,100,0]),("get_local_matrix",[-ax,100,0]),("get_relative_matrix",[-ax,100,0])):
        matrix=(await call(name,object_id=a))["matrix"]
        if matrix!=offset+basis: raise ValueError("native matrix mismatch")
    seconds=(await call("get_time_seconds",frame=1))["seconds"]
    if abs(seconds-1/24)>1e-12: raise ValueError("native time mismatch")
    if await call("get_stored_int",object_id=s,parameter="sphere.segments")!={"value":24}: raise ValueError("stored Int32 mismatch")
    if abs((await call("get_stored_float",object_id=s,parameter="sphere.radius"))["value"]-75.)>1e-12:
        raise ValueError("stored Float mismatch")
    # The intensity was verified with GetParameter after SetParameter above.
    # LightObject description values need not exist in its raw BaseContainer.
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_stored_float"],"arguments":{"object_id":light,"parameter":"light.intensity_permille"}})
    if not bad.isError: raise ValueError("virtual parameter accepted as stored data")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_stored_int"],"arguments":{"object_id":s,"parameter":"sphere.radius"}})
    if not bad.isError: raise ValueError("wrong stored parameter type accepted")
    if await call("get_parent",object_id=mesh)!={"object_id":group}: raise ValueError("managed parent mismatch")
    if await call("get_first_child",object_id=extrude)!={"object_id":spline}: raise ValueError("managed child mismatch")
    if await call("get_next_sibling",object_id=camera)!={"object_id":light}: raise ValueError("managed sibling mismatch")
    if await call("get_next_sibling",object_id=spline)!={"object_id":""}: raise ValueError("absent sibling mismatch")
    discovered=await call("discover_parameters",object_id=s)
    if discovered!={"kind":"sphere","parameters":["sphere.radius","sphere.segments"],"writable_parameters":["sphere.radius","sphere.segments"]}:
        raise ValueError("dynamic sphere discovery mismatch")
    if await call("discover_parameters",object_id=group)!={"kind":"null","parameters":[],"writable_parameters":[]}:
        raise ValueError("dynamic null discovery mismatch")
    if await call("discover_parameters",object_id=a)!={"kind":"cube","parameters":["cube.dimensions","cube.fillet"],"writable_parameters":["cube.dimensions","cube.fillet"]}:
        raise ValueError("dynamic vector discovery mismatch")
    fillet={"object_id":a,"parameter":"cube.fillet"}
    if await call("set_boolean_parameter",**fillet,value=True)!={"parameter":"cube.fillet","value":True}: raise ValueError("boolean write mismatch")
    if await call("get_boolean_parameter",**fillet)!={"parameter":"cube.fillet","value":True}: raise ValueError("boolean read mismatch")
    await call("begin_edit_transaction")
    await call("set_boolean_parameter",**fillet,value=False)
    await call("rollback_edit_transaction")
    if await call("get_boolean_parameter",**fillet)!={"parameter":"cube.fillet","value":True}: raise ValueError("boolean rollback mismatch")
    await call("set_boolean_parameter",**fillet,value=False)
    await call("begin_edit_transaction")
    await call("set_boolean_parameter",**fillet,value=True)
    if await call("clear_fillet_if_enabled",object_id=a)!={"value":False}: raise ValueError("true result branch mismatch")
    if await call("clear_fillet_if_enabled",object_id=a)!={"value":False}: raise ValueError("false result branch mismatch")
    await call("rollback_edit_transaction")
    target={"position":[0,350,0],"rotation_mrad":[0,0,0],"scale_permille":[1200,1500,800]}
    write={"capability_id":ids["set_transform"],"arguments":{"object_id":s,**target}}
    bad=await session.call_tool("invoke_capability",arguments=write)
    if not bad.isError: raise ValueError("write composition without transaction accepted")
    invalid=await session.call_tool("invoke_batch",arguments={"calls":[
        {"capability_id":ids["begin_edit_transaction"],"arguments":{}},
        {"capability_id":ids["set_transform"],"arguments":{"object_id":s,**target,"scale_permille":[0,1000,1000]}}]})
    if not invalid.isError: raise ValueError("invalid composition batch accepted")
    await call("begin_edit_transaction")
    if await call("set_transform",object_id=s,**target)!=target: raise ValueError("composed transform write mismatch")
    await call("commit_edit_transaction")
    composed=await session.call_tool("invoke_batch",arguments={"calls":[{"capability_id":ids["inspect_transform"],"arguments":{"object_id":s}}]})
    if composed.isError or composed.structuredContent!={"completed":True,"outcomes":[{"capability_id":ids["inspect_transform"],"status":"verified","result":target}]}:
        raise ValueError("composed transform read mismatch")
    # A real subtree, material lifetime and rollback are exercised separately
    # from the final scene so existing persistent identities remain stable.
    branch=(await call("create_object",kind="null",parent_id=group))["object_id"]
    child=(await call("create_object",kind="cube",parent_id=branch))["object_id"]
    await call("begin_edit_transaction")
    await call("set_position",object_id=child,position=[12,0,0])
    if await call("delete_object",object_id=branch,expected_count=2)!={"object_id":branch,"deleted_count":2,"verified":True}:
        raise ValueError("edit then delete subtree failed")
    await call("rollback_edit_transaction")
    await call("begin_edit_transaction")
    if await call("delete_object",object_id=branch,expected_count=2)!={"object_id":branch,"deleted_count":2,"verified":True}:
        raise ValueError("subtree deletion mismatch")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["inspect_object"],"arguments":{"object_id":child}})
    if not bad.isError: raise ValueError("deleted child remained")
    await call("rollback_edit_transaction")
    if (await call("inspect_object",object_id=child))["parent_id"]!=branch: raise ValueError("subtree undo mismatch")
    await call("delete_object",object_id=branch,expected_count=2)
    orphan=(await call("create_material",rgb_permille=[100,300,500]))["material_id"]
    await call("begin_edit_transaction")
    if await call("delete_material",material_id=orphan)!={"material_id":orphan,"verified":True}: raise ValueError("material deletion mismatch")
    await call("rollback_edit_transaction")
    if await call("get_material_color",material_id=orphan)!={"rgb_permille":[100,300,500]}: raise ValueError("material undo mismatch")
    await call("delete_material",material_id=orphan)
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["delete_material"],"arguments":{"material_id":material}})
    if not bad.isError: raise ValueError("assigned material deletion accepted")
    await call("begin_edit_transaction")
    if await call("detach_material",object_id=mesh,material_id=material)!={"material_id":material,"verified":True}:
        raise ValueError("material detach mismatch")
    await call("delete_material",material_id=material)
    await call("rollback_edit_transaction")
    if await call("get_material_color",material_id=material)!={"rgb_permille":[200,600,900]}:
        raise ValueError("detached material rollback mismatch")
    if await call("get_material_assignment",object_id=mesh)!={"material_id":material}:
        raise ValueError("material detach undo mismatch")
    # Nested recipe, conditional branch, and actual output-to-input dataflow.
    transform_args={"parent_id":group,"position":[7,8,9],"rotation_mrad":[0,0,0],"scale_permille":[1000]*3}
    composed=await session.call_tool("invoke_batch",arguments={"calls":[
        {"capability_id":ids["begin_edit_transaction"],"arguments":{}},
        {"capability_id":ids["create_transformed_cube"],"arguments":{**transform_args,"enable_fillet":True}}]})
    if composed.isError or not composed.structuredContent["completed"]: raise ValueError("nested composition failed")
    created=composed.structuredContent["outcomes"][1]["result"]
    if created["position"]!=[7,8,9] or created["parent_id"]!=group or created["kind"]!="cube":
        raise ValueError("allocation composition result mismatch")
    if await call("copy_position",source_id=a,object_id=created["object_id"])!={"position":[-ax,100,0]}:
        raise ValueError("verified result dataflow mismatch")
    await call("commit_edit_transaction")
    await call("delete_object",object_id=created["object_id"],expected_count=1)
    await call("begin_edit_transaction")
    await call("create_transformed_cube",**transform_args,enable_fillet=False)
    await call("rollback_edit_transaction")
    await call("begin_edit_transaction")
    ephemeral=(await call("create_object",kind="null",parent_id=group))["object_id"]
    await call("delete_object",object_id=ephemeral,expected_count=1)
    ephemeral_material=(await call("create_material",rgb_permille=[10,20,30]))["material_id"]
    await call("delete_material",material_id=ephemeral_material)
    await call("rollback_edit_transaction")
    await call("set_position",object_id=camera,position=[0,180,-950])
    if await call("render_preview",object_id=camera,width=96,height=64)!={"width":96,"height":64,"verified":True}: raise ValueError("first preview mismatch")
    if await call("render_preview",object_id=camera,width=128,height=96)!={"width":128,"height":96,"verified":True}: raise ValueError("second preview mismatch")
    print("OMNI_STAGE scene_save",flush=True)
    if await call("verify_reflection_invocation")!={"verified":True}: raise ValueError("reflected invocation mismatch")
    if await call("save_scene")!={"objects":RPC["SCENE_OBJECTS"],"verified":True}: raise ValueError("save mismatch")
    bad=await session.call_tool("invoke_capability",arguments={"capability_id":ids["get_position"],"arguments":{"object_id":a}})
    if not bad.isError: raise ValueError("closed session accepted")
