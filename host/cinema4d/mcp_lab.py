"""Bounded MCP stdio lab using the official v1 SDK; not a persistent server."""
import asyncio
import tempfile
import importlib.util
import json
import os
from pathlib import Path
import runpy
import secrets
import socket
import sys
import threading
from typing import Annotated, Literal
from pydantic import BaseModel, Field

Dimension=Annotated[int,Field(strict=True,ge=1,le=10000)]
Dimensions=Annotated[list[Dimension],Field(min_length=3,max_length=3)]
Scope=Literal['disposable_scratch_cube']

class HostInfo(BaseModel):
    host: str
    version: int
    pid: int
    scope: Scope
    persistent: Literal[False]

class Capabilities(BaseModel):
    operations: list[str]
    scope: Scope

class CubeRead(BaseModel):
    dimensions: Dimensions
    scope: Scope

class CubeWrite(CubeRead):
    verified: Literal[True]

class CityResult(BaseModel):
    buildings: int
    total_height: int
    tallest: int
    verified: Literal[True]

def stage(value):
    print('OMNI_STAGE '+value,flush=True)

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
NAMES={"get_host_info","list_capabilities","read_cube_dimensions","set_cube_dimensions"}

class ScratchSession:
    """One read and one compare-and-set plus readback. Never auto-retry."""
    def __init__(self,port,token,timeout=12):
        self.timeout=timeout
        self.port=port
        self.token=token
        self.sock=None
        self.before=None
        self.phase=0
        self.lock=threading.Lock()
    def connect(self):
        with socket.create_connection(("127.0.0.1",self.port),timeout=self.timeout) as sock:
            sock.sendall(bytes([self.token[0]^1])+self.token[1:])
            if RPC["recv_exact"](sock,1)!=b"\0": raise RuntimeError("authentication rejection failed")
        self.sock=socket.create_connection(("127.0.0.1",self.port),timeout=self.timeout)
        self.sock.sendall(self.token)
        if RPC["recv_exact"](self.sock,1)!=b"\1": raise RuntimeError("authentication failed")
    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock=None
    def read(self):
        with self.lock:
            if self.phase!=0: raise ValueError("read already attempted")
            self.phase=-1
            try:
                self.connect()
                self.sock.sendall(RPC["read"](1))
                raw=RPC["recv_exact"](self.sock,RPC["RES"].size)
                self.before=RPC["parse_response"](raw,1)[0]
                self.phase=1
                return {"dimensions":list(self.before),"scope":"disposable_scratch_cube"}
            except Exception:
                self.close()
                raise
    def write(self,expected,desired):
        with self.lock:
            if not RPC["dims"](expected) or not RPC["dims"](desired):
                raise ValueError("invalid dimensions")
            if self.phase!=1 or tuple(expected)!=self.before:
                raise ValueError("read required or expected value mismatch")
            self.phase=-1
            try:
                self.sock.sendall(RPC["REQ"].pack(RPC["MAGIC"],1,2,*expected,*desired)+RPC["read"](2))
                raw=RPC["recv_exact"](self.sock,2*RPC["RES"].size)
                actual=RPC["parse_response"](raw,2)
                if actual!=[tuple(desired),tuple(desired)]: raise RuntimeError("native readback mismatch")
                return {"dimensions":list(actual[-1]),"scope":"disposable_scratch_cube","verified":True}
            finally:
                self.close()

def scene_module():
    # Register a real module so SDK/Pydantic introspection can resolve annotations.
    name="omni_scene_mcp_lab"
    if name not in sys.modules:
        spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name("scene_mcp.py"))
        module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module
        spec.loader.exec_module(module)
    return sys.modules[name]

def run_server():
    from mcp.server.fastmcp import FastMCP
    config=json.loads(os.environ.pop("OMNI_MCP_SESSION"))
    token=bytes.fromhex(config["token"])
    if len(token)!=32 or type(config["port"]) is not int or not 1<=config["port"]<=65535:
        raise ValueError("invalid session")
    session=ScratchSession(config["port"],token,timeout=100 if config.get("scene") is True else 12)
    server=FastMCP("OmniBridge Scratch Lab")
    if config.get("scene") is True:
        scene_module().register(server,session,config.get("scene_catalog"),
                                start_sequence=config.get("sequence",0),namespace=config.get("namespace"))
        try: server.run(transport="stdio")
        finally: session.close()
        return
    if config.get("city") is True:
        @server.tool()
        def generate_city(rows: Annotated[int,Field(strict=True,ge=1,le=8)], cols: Annotated[int,Field(strict=True,ge=1,le=8)], spacing: Annotated[int,Field(strict=True,ge=100,le=500)], base: Annotated[int,Field(strict=True,ge=50,le=500)], variation: Annotated[int,Field(strict=True,ge=1,le=500)], seed: Annotated[int,Field(strict=True,ge=0,le=65535)]) -> CityResult:
            """Build a new disposable grid of native cube buildings and verify their saved scene."""
            raw=RPC["city_request"](rows,cols,spacing,base,variation,seed)
            with session.lock:
                if session.phase!=0: raise ValueError("city already attempted")
                session.phase=-1
                try:
                    session.connect()
                    session.sock.sendall(raw)
                    count,total,tallest=RPC["city_response"](raw,RPC["recv_exact"](session.sock,RPC["RES"].size))
                    return CityResult(buildings=count,total_height=total,tallest=tallest,verified=True)
                finally:
                    session.close()
        server.run(transport="stdio")
        return
    @server.tool()
    def get_host_info() -> HostInfo:
        """Return launch-time host identity and the restricted lab scope."""
        return HostInfo(**config["mcp_info"],scope="disposable_scratch_cube",persistent=False)
    @server.tool()
    def list_capabilities() -> Capabilities:
        """List only the reviewed operations exposed by this bounded session."""
        return Capabilities(operations=sorted(NAMES),scope="disposable_scratch_cube")
    @server.tool()
    def read_cube_dimensions() -> CubeRead:
        """Read a newly allocated scratch cube. Once per session."""
        return CubeRead(**session.read())
    @server.tool()
    def set_cube_dimensions(expected: Dimensions, desired: Dimensions) -> CubeWrite:
        """Compare and set scratch cube dimensions, then read back. Once after read."""
        return CubeWrite(**session.write(expected,desired))
    try:
        server.run(transport="stdio")
    finally:
        session.close()

async def check_session(config,errlog=None):
    stage('sdk_import')
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    env=RPC["child_environment"](os.environ)
    env["OMNI_MCP_SESSION"]=json.dumps(config)
    parameters=StdioServerParameters(command=sys.executable,args=["-I",str(Path(__file__).resolve()),"--server"],env=env)
    stage('stdio_connect')
    async with stdio_client(parameters,errlog=errlog if errlog is not None else sys.stderr) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            stage('initialize')
            initialized=await session.initialize()
            if initialized.serverInfo.name!="OmniBridge Scratch Lab": raise ValueError("unexpected server")
            stage('list_tools')
            listed=await session.list_tools()
            if config.get("scene") is True:
                stage("scene_compose")
                await scene_module().check(session,listed)
                stage("session_close")
                return
            if config.get("city") is True:
                if {tool.name for tool in listed.tools}!={"generate_city"}: raise ValueError("unexpected city surface")
                stage("invalid_arguments")
                bad=await session.call_tool("generate_city",arguments={"rows":9,"cols":6,"spacing":200,"base":100,"variation":400,"seed":1})
                if not bad.isError: raise ValueError("invalid city accepted")
                stage("city_generate")
                args={"rows":6,"cols":6,"spacing":200,"base":100,"variation":400,"seed":secrets.randbelow(65536)}
                result=await session.call_tool("generate_city",arguments=args)
                layout=RPC["city_layout"](RPC["city_request"](**args))
                expected={"buildings":len(layout),"total_height":sum(h for _,h,_,_ in layout),"tallest":max(h for _,h,_,_ in layout),"verified":True}
                if result.isError or result.structuredContent!=expected: raise ValueError("city MCP response mismatch")
                stage("replay_rejection")
                replay=await session.call_tool("generate_city",arguments=args)
                if not replay.isError: raise ValueError("city replay accepted")
                stage("session_close")
                return
            if {tool.name for tool in listed.tools}!=NAMES: raise ValueError("unexpected tool surface")
            async def call(name,args=None):
                result=await session.call_tool(name,arguments=args or {})
                if result.isError or not isinstance(result.structuredContent,dict):
                    raise RuntimeError("MCP tool failed")
                return result.structuredContent
            stage("host_info")
            info=await call("get_host_info")
            if any(info.get(k)!=v for k,v in config["mcp_info"].items()) or info.get("persistent") is not False:
                raise ValueError("host metadata mismatch")
            stage("capabilities")
            if set((await call("list_capabilities"))["operations"])!=NAMES:
                raise ValueError("capability mismatch")
            stage("invalid_arguments")
            invalid=await session.call_tool("set_cube_dimensions",arguments={"expected":[0,2,3],"desired":[4,5,6]})
            if not invalid.isError: raise ValueError("invalid dimensions accepted")
            stage("native_read")
            before=(await call("read_cube_dimensions"))["dimensions"]
            if not RPC["dims"](before): raise ValueError("invalid native read")
            desired=[secrets.randbelow(900)+101 for _ in range(3)]
            if desired==before: desired=[1,2,3] if before!=[1,2,3] else [4,5,6]
            stage("native_write")
            result=await call("set_cube_dimensions",{"expected":before,"desired":desired})
            if result.get("dimensions")!=desired or result.get("verified") is not True:
                raise ValueError("MCP native readback mismatch")
            stage("replay_rejection")
            replay=await session.call_tool("read_cube_dimensions",arguments={})
            if not replay.isError: raise ValueError("repeated read accepted")
            stage("session_close")

def run_client(config):
    if config.get("scene") is not True:
        asyncio.run(asyncio.wait_for(check_session(config),timeout=35))
        return
    with tempfile.TemporaryFile(mode="w+",encoding="utf-8",errors="replace") as errlog:
        try:
            asyncio.run(asyncio.wait_for(check_session(config,errlog),timeout=100))
        finally:
            errlog.seek(0)
            # Never forward raw SDK log lines, only exact allowlisted markers.
            for line in errlog.read(32768).splitlines():
                if line in {"OMNI_SERVER_STAGE "+s for s in RPC["SERVER_STAGES"]} or line in {"OMNI_SERVER_ERROR "+s for s in RPC["ERROR_TYPES"]}:
                    print(line,flush=True)


if __name__=="__main__" and sys.argv[1:]==["--server"]:
    run_server()
