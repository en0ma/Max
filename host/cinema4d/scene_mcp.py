"""Composable MCP tools for a bounded, isolated, multi-request scene."""
import secrets
import sys
from pathlib import Path
import runpy
from typing import Annotated, Literal
from pydantic import BaseModel, Field

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
Position=Annotated[list[Annotated[int,Field(strict=True,ge=-10000,le=10000)]],Field(min_length=3,max_length=3)]
Size=Annotated[list[Annotated[int,Field(strict=True,ge=1,le=10000)]],Field(min_length=3,max_length=3)]
Kind=Literal["null","cube","sphere"]
KINDS={"null":1,"cube":2,"sphere":3}
CATALOG=runpy.run_path(str(Path(__file__).resolve().parents[2]/"capability_registry"/"scene_catalog.py"))
TOOLS={row["name"] for row in CATALOG["contracts"]()}
class ObjectInfo(BaseModel):
    object_id:str
    kind:Kind
    parent_id:str
class PositionResult(BaseModel):
    position:Position
class SizeResult(BaseModel):
    dimensions:Size
class CatalogResult(BaseModel):
    capabilities:list[dict]
class SaveResult(BaseModel):
    objects:int
    verified:Literal[True]

def trace(stage):
    print("OMNI_SERVER_STAGE "+stage,file=sys.stderr,flush=True)

def register(server,session,manifest=None):
    rows=CATALOG["lab_catalog"](manifest)
    operations={row["name"]:row["opcode"] for row in rows}
    namespace=secrets.token_hex(16)
    sequence=0
    closed=False
    def opaque(i): return namespace+":"+str(i) if i else ""
    def local(value):
        if not isinstance(value,str) or not value.startswith(namespace+":"):
            raise ValueError("foreign scene identity")
        n=value[len(namespace)+1:]
        if not n.isascii() or not n.isdecimal() or len(n)>2 or not 1<=int(n)<=64 or str(int(n))!=n:
            raise ValueError("invalid object identity")
        return int(n)
    def exchange(op,ident=0,x=0,y=0,z=0):
        nonlocal sequence,closed
        trace("exchange_enter")
        with session.lock:
            if closed: raise ValueError("scene closed")
            trace("frame_encode")
            raw=RPC["scene_request"](sequence+1,op,ident,x,y,z)
            sequence+=1
            try:
                trace("socket_connect")
                if session.sock is None: session.connect()
                trace("socket_send")
                session.sock.sendall(raw)
                status,result=RPC["scene_response"](raw,RPC["recv_exact"](session.sock,RPC["RES"].size))
            except Exception:
                closed=True
                session.close()
                raise
            if status: raise ValueError("object missing or operation unsupported")
            if op==10:
                closed=True
                session.close()
            return result
    def info(result):
        i,k,p=result
        return ObjectInfo(object_id=opaque(i),kind=next(name for name,value in KINDS.items() if value==k),parent_id=opaque(p))
    def create_object(kind:str,parent_id:str="")->ObjectInfo:
        """Create a reviewed null, cube or sphere; optionally parent it in this scene."""
        trace("handler_enter")
        try:
            # FastMCP may JSON-decode string-valued Literal arguments (notably "null").
            # Plain str preserves the wire value; keep the reviewed allowlist explicit.
            if type(kind) is not str or kind not in KINDS:
                raise ValueError("unsupported primitive kind")
            result=info(exchange(operations["create_object"],KINDS[kind],local(parent_id) if parent_id else 0))
            trace("handler_return")
            return result
        except Exception as exc:
            print("OMNI_SERVER_ERROR "+RPC["error_type"](exc),file=sys.stderr,flush=True)
            raise
    def set_position(object_id:str,position:Position)->PositionResult:
        """Set local position (integer scene units) and return native readback."""
        return PositionResult(position=[n-10000 for n in exchange(operations["set_position"],local(object_id),*(v+10000 for v in position))])
    def get_position(object_id:str)->PositionResult:
        return PositionResult(position=[n-10000 for n in exchange(operations["get_position"],local(object_id))])
    def set_cube_dimensions(object_id:str,dimensions:Size)->SizeResult:
        return SizeResult(dimensions=list(exchange(operations["set_cube_dimensions"],local(object_id),*dimensions)))
    def get_cube_dimensions(object_id:str)->SizeResult:
        return SizeResult(dimensions=list(exchange(operations["get_cube_dimensions"],local(object_id))))
    def inspect_object(object_id:str)->ObjectInfo:
        return info(exchange(operations["inspect_object"],local(object_id)))
    def save_scene()->SaveResult:
        """Save and independently reopen the managed document. Closes the session."""
        count,_,_=exchange(operations["save_scene"])
        return SaveResult(objects=count,verified=True)

    handlers={f.__name__:f for f in (create_object,set_position,get_position,set_cube_dimensions,
                                    get_cube_dimensions,inspect_object,save_scene)}
    for row in rows:
        server.add_tool(handlers[row["name"]],name=row["name"],description=row["description"])
    @server.tool()
    def list_capabilities()->CatalogResult:
        """List reviewed lab contracts and their SDK discovery evidence; no production authorization."""
        return CatalogResult(capabilities=rows)

async def check(session,listed):
    if {tool.name for tool in listed.tools}!=TOOLS|{"list_capabilities"}: raise ValueError("unexpected scene tool surface")
    async def call(name,**args):
        r=await session.call_tool(name,arguments=args)
        if r.isError:
            # Emit only fixed diagnostic categories, never the SDK error text.
            details=" ".join(getattr(c,"text","") for c in r.content).lower()
            category=next((label for needle,label in (("validation error","validation"),("unexpected keyword","unexpected_keyword"),("not defined","name_error"),("has no attribute","attribute_error"),("missing","missing_argument"),("not found","not_found")) if needle in details),"tool_error")
            print("OMNI_TOOL_ERROR "+category,flush=True)
            raise RuntimeError("scene tool failed")
        if not isinstance(r.structuredContent,dict):
            print("OMNI_TOOL_ERROR missing_structured_result",flush=True)
            raise RuntimeError("scene tool result missing")
        return r.structuredContent
    # Explicit root sentinel avoids nullable-union schema differences between SDK versions.
    print("OMNI_STAGE scene_catalog",flush=True)
    result=await session.call_tool("list_capabilities",arguments={})
    if result.isError or not isinstance(result.structuredContent,dict): raise ValueError("catalog discovery failed")
    observed=result.structuredContent.get("capabilities",[])
    if {row["name"] for row in observed}!=TOOLS or any(row["runtime_enabled"] is not False for row in observed): raise ValueError("unexpected catalog")
    print("OMNI_STAGE scene_create",flush=True)
    for bad_kind in ("unreviewed",None):
        bad=await session.call_tool("create_object",arguments={"kind":bad_kind,"parent_id":""})
        if not bad.isError: raise ValueError("unsupported primitive accepted")
    group=(await call("create_object",kind="null",parent_id=""))["object_id"]
    a=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    b=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    s=(await call("create_object",kind="sphere",parent_id=group))["object_id"]
    if len({group,a,b,s})!=4: raise ValueError("duplicate IDs")
    print("OMNI_STAGE scene_transform",flush=True)
    ax=secrets.randbelow(100)+200
    for obj,pos in ((a,[-ax,100,0]),(b,[ax,150,0]),(s,[0,350,0])):
        if (await call("set_position",object_id=obj,position=pos))["position"]!=pos: raise ValueError("position mismatch")
    for obj,size in ((a,[100,200,100]),(b,[150,300,150])):
        if (await call("set_cube_dimensions",object_id=obj,dimensions=size))["dimensions"]!=size: raise ValueError("size mismatch")
    if (await call("inspect_object",object_id=b))!={"object_id":b,"kind":"cube","parent_id":group}: raise ValueError("identity mismatch")
    if (await call("get_position",object_id=a))["position"]!=[-ax,100,0]: raise ValueError("position lost")
    if (await call("get_cube_dimensions",object_id=b))["dimensions"]!=[150,300,150]: raise ValueError("size lost")
    # Valid session namespace but unallocated slot: must reach native stale rejection.
    stale=a.rsplit(":",1)[0]+":64"
    for target in (stale,"foreign:1"):
        bad=await session.call_tool("inspect_object",arguments={"object_id":target})
        if not bad.isError: raise ValueError("invalid identity accepted")
    wrong=await session.call_tool("set_cube_dimensions",arguments={"object_id":s,"dimensions":[1,2,3]})
    if not wrong.isError: raise ValueError("unsupported parameter accepted")
    print("OMNI_STAGE scene_save",flush=True)
    if await call("save_scene")!={"objects":4,"verified":True}: raise ValueError("save mismatch")
    bad=await session.call_tool("get_position",arguments={"object_id":a})
    if not bad.isError: raise ValueError("closed session accepted")
