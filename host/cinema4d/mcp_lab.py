"""Bounded MCP stdio lab using the official v1 SDK; not a persistent server."""
import asyncio
import json
import os
from pathlib import Path
import runpy
import secrets
import socket
import sys
import threading
from typing import Annotated

RPC=runpy.run_path(str(Path(__file__).with_name("rpc_lab.py")))
NAMES={"get_host_info","list_capabilities","read_cube_dimensions","set_cube_dimensions"}

class ScratchSession:
    """One read and one compare-and-set plus readback. Never auto-retry."""
    def __init__(self,port,token):
        self.port=port
        self.token=token
        self.sock=None
        self.before=None
        self.phase=0
        self.lock=threading.Lock()
    def connect(self):
        with socket.create_connection(("127.0.0.1",self.port),timeout=12) as sock:
            sock.sendall(bytes([self.token[0]^1])+self.token[1:])
            if RPC["recv_exact"](sock,1)!=b"\0": raise RuntimeError("authentication rejection failed")
        self.sock=socket.create_connection(("127.0.0.1",self.port),timeout=12)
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

def run_server():
    from mcp.server.fastmcp import FastMCP
    from pydantic import Field
    # Resolve annotations in module globals for SDK/Pydantic schema generation.
    global Dimension, Dimensions
    Dimension=Annotated[int,Field(strict=True,ge=1,le=10000)]
    Dimensions=Annotated[list[Dimension],Field(min_length=3,max_length=3)]
    config=json.loads(os.environ.pop("OMNI_MCP_SESSION"))
    token=bytes.fromhex(config["token"])
    if len(token)!=32 or type(config["port"]) is not int or not 1<=config["port"]<=65535:
        raise ValueError("invalid session")
    session=ScratchSession(config["port"],token)
    server=FastMCP("OmniBridge Scratch Lab")
    @server.tool()
    def get_host_info() -> dict:
        """Return launch-time host identity and the restricted lab scope."""
        return {**config["mcp_info"],"scope":"disposable_scratch_cube","persistent":False}
    @server.tool()
    def list_capabilities() -> dict:
        """List only the reviewed operations exposed by this bounded session."""
        return {"operations":sorted(NAMES),"scope":"disposable_scratch_cube"}
    @server.tool()
    def read_cube_dimensions() -> dict:
        """Read a newly allocated scratch cube. Once per session."""
        return session.read()
    @server.tool()
    def set_cube_dimensions(expected: Dimensions, desired: Dimensions) -> dict:
        """Compare and set scratch cube dimensions, then read back. Once after read."""
        return session.write(expected,desired)
    try:
        server.run(transport="stdio")
    finally:
        session.close()

async def check_session(config):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    env={k:v for k,v in os.environ.items() if k.upper() in
         {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","SYSTEMDRIVE","HOME","USERPROFILE","LD_LIBRARY_PATH"}}
    env["OMNI_MCP_SESSION"]=json.dumps(config)
    parameters=StdioServerParameters(command=sys.executable,args=["-I",str(Path(__file__).resolve()),"--server"],env=env)
    async with stdio_client(parameters) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            initialized=await session.initialize()
            if initialized.serverInfo.name!="OmniBridge Scratch Lab": raise ValueError("unexpected server")
            listed=await session.list_tools()
            if {tool.name for tool in listed.tools}!=NAMES: raise ValueError("unexpected tool surface")
            async def call(name,args=None):
                result=await session.call_tool(name,arguments=args or {})
                if result.isError or not isinstance(result.structuredContent,dict):
                    raise RuntimeError("MCP tool failed")
                return result.structuredContent
            info=await call("get_host_info")
            if any(info.get(k)!=v for k,v in config["mcp_info"].items()) or info.get("persistent") is not False:
                raise ValueError("host metadata mismatch")
            if set((await call("list_capabilities"))["operations"])!=NAMES:
                raise ValueError("capability mismatch")
            invalid=await session.call_tool("set_cube_dimensions",arguments={"expected":[0,2,3],"desired":[4,5,6]})
            if not invalid.isError: raise ValueError("invalid dimensions accepted")
            before=(await call("read_cube_dimensions"))["dimensions"]
            if not RPC["dims"](before): raise ValueError("invalid native read")
            desired=[secrets.randbelow(900)+101 for _ in range(3)]
            if desired==before: desired=[1,2,3] if before!=[1,2,3] else [4,5,6]
            result=await call("set_cube_dimensions",{"expected":before,"desired":desired})
            if result.get("dimensions")!=desired or result.get("verified") is not True:
                raise ValueError("MCP native readback mismatch")
            replay=await session.call_tool("read_cube_dimensions",arguments={})
            if not replay.isError: raise ValueError("repeated read accepted")

def run_client(config):
    asyncio.run(asyncio.wait_for(check_session(config),timeout=35))

if __name__=="__main__" and sys.argv[1:]==["--server"]:
    run_server()
