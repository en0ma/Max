"""Composable MCP tools for a bounded, isolated, multi-request scene."""
import secrets
from pathlib import Path
import runpy
from typing import Annotated, Literal
from pydantic import BaseModel, Field

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
Position=Annotated[list[Annotated[int,Field(strict=True,ge=-10000,le=10000)]],Field(min_length=3,max_length=3)]
Size=Annotated[list[Annotated[int,Field(strict=True,ge=1,le=10000)]],Field(min_length=3,max_length=3)]
Kind=Literal["null","cube","sphere"]
KINDS={"null":1,"cube":2,"sphere":3}
TOOLS={"create_object","set_position","get_position","set_cube_dimensions","get_cube_dimensions","inspect_object","save_scene"}
class ObjectInfo(BaseModel):
    object_id:str
    kind:Kind
    parent_id:str|None
class PositionResult(BaseModel):
    position:Position
class SizeResult(BaseModel):
    dimensions:Size
class SaveResult(BaseModel):
    objects:int
    verified:Literal[True]

def register(server,session):
    namespace=secrets.token_hex(16)
    sequence=0
    closed=False
    def opaque(i): return namespace+":"+str(i) if i else None
    def local(value):
        if not isinstance(value,str) or not value.startswith(namespace+":"):
            raise ValueError("foreign scene identity")
        n=value[len(namespace)+1:]
        if not n.isascii() or not n.isdecimal() or len(n)>2 or not 1<=int(n)<=64 or str(int(n))!=n:
            raise ValueError("invalid object identity")
        return int(n)
    def exchange(op,ident=0,x=0,y=0,z=0):
        nonlocal sequence,closed
        with session.lock:
            if closed: raise ValueError("scene closed")
            raw=RPC["scene_request"](sequence+1,op,ident,x,y,z)
            sequence+=1
            try:
                if session.sock is None: session.connect()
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
    @server.tool()
    def create_object(kind:Kind,parent_id:str|None=None)->ObjectInfo:
        """Create a native object, optionally parented to an existing object in this scene."""
        return info(exchange(4,KINDS[kind],local(parent_id) if parent_id is not None else 0))
    @server.tool()
    def set_position(object_id:str,position:Position)->PositionResult:
        """Set local position (integer scene units) and return native readback."""
        return PositionResult(position=[n-10000 for n in exchange(5,local(object_id),*(v+10000 for v in position))])
    @server.tool()
    def get_position(object_id:str)->PositionResult:
        return PositionResult(position=[n-10000 for n in exchange(6,local(object_id))])
    @server.tool()
    def set_cube_dimensions(object_id:str,dimensions:Size)->SizeResult:
        return SizeResult(dimensions=list(exchange(7,local(object_id),*dimensions)))
    @server.tool()
    def get_cube_dimensions(object_id:str)->SizeResult:
        return SizeResult(dimensions=list(exchange(8,local(object_id))))
    @server.tool()
    def inspect_object(object_id:str)->ObjectInfo:
        return info(exchange(9,local(object_id)))
    @server.tool()
    def save_scene()->SaveResult:
        """Save and independently reopen the managed document. Closes the session."""
        count,_,_=exchange(10)
        return SaveResult(objects=count,verified=True)

async def check(session,listed):
    if {tool.name for tool in listed.tools}!=TOOLS: raise ValueError("unexpected scene tool surface")
    async def call(name,**args):
        r=await session.call_tool(name,arguments=args)
        if r.isError or not isinstance(r.structuredContent,dict): raise RuntimeError("scene tool failed")
        return r.structuredContent
    group=(await call("create_object",kind="null"))["object_id"]
    a=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    b=(await call("create_object",kind="cube",parent_id=group))["object_id"]
    s=(await call("create_object",kind="sphere",parent_id=group))["object_id"]
    if len({group,a,b,s})!=4: raise ValueError("duplicate IDs")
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
    if await call("save_scene")!={"objects":4,"verified":True}: raise ValueError("save mismatch")
    bad=await session.call_tool("get_position",arguments={"object_id":a})
    if not bad.isError: raise ValueError("closed session accepted")
