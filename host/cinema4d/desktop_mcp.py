"""Attach the four generic MCP tools to an explicitly selected desktop scene.

Never launches or terminates Cinema 4D. Native execution belongs to the
plugin's nonblocking main-thread dialog and the existing typed OB03 ABI.
"""
import argparse
import asyncio
from contextlib import contextmanager
import csv
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from capability_registry.desktop import rows as desktop_rows, OBJECT_TYPES, TAG_TYPES, MODELING_COMMANDS, GEOMETRY_WRITES
from host.cinema4d.external_session import ExternalSession, RESULT, ARG, PARAMETER_TYPES
from host.cinema4d.native_mcp import NativeProcess, publish
from host.cinema4d.plugin_bundle import verify
from host.cinema4d.receipt_reads import ReceiptRead

ROOT=Path(__file__).resolve().parents[2]
GRANT=re.compile(rb"OBD1 ([a-f0-9]{32}) ([a-f0-9]{64})")

def regular_bytes(path,limit):
    if path.is_symlink() or not path.is_file():raise ValueError("desktop receipt must be a regular file")
    with path.open("rb") as stream:value=stream.read(limit+1)
    if not value or len(value)>limit:raise ValueError("desktop receipt size")
    return value

def session_directory(path):
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("desktop directory links unsupported")
    path=path.resolve(strict=True)
    if not path.is_dir() or not re.fullmatch("omni-[a-f0-9]{32}",path.name):raise ValueError("desktop session directory")
    return path

def private_directory(path):
    path.mkdir(mode=0o700)
    if os.name=="nt":
        # Remove inherited Windows permissions before writing the bearer.
        result=subprocess.run(["whoami","/user","/fo","csv","/nh"],check=True,capture_output=True,text=True)
        entries=list(csv.reader(result.stdout.splitlines()))
        if len(entries)!=1 or len(entries[0])!=2 or not re.fullmatch(r"S-1-5-[0-9-]+",entries[0][1]):
            raise RuntimeError("could not identify desktop Windows account")
        subprocess.run(["icacls",str(path),"/inheritance:r","/grant:r","*"+entries[0][1]+":(OI)(CI)F"],
                       check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)

def prepare(workspace):
    workspace=Path(workspace).absolute()
    if any(p.is_symlink() for p in (workspace,*workspace.parents)):raise ValueError("desktop workspace links unsupported")
    workspace.mkdir(parents=True,exist_ok=True)
    directory=workspace/("omni-"+secrets.token_hex(16))
    if not str(directory).isascii():raise ValueError("ASCII desktop workspace required")
    try:
        private_directory(directory)
        grant=b"OBD1 "+directory.name[5:].encode()+b" "+secrets.token_hex(32).encode()
        publish(directory/"desktop.session",grant)
    except BaseException:
        if directory.is_dir() and not any(directory.iterdir()):directory.rmdir()
        raise
    return directory

def checkout_revision():
    return subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()

def host_build(version):
    match=re.fullmatch(r"([1-9][0-9]{3})\.([0-9])\.([0-9]{1,2})",version)
    if match is None:raise ValueError("unsupported desktop host version")
    major,minor,patch=map(int,match.groups())
    return str(major*1000+minor*100+patch)

class NoOwnedProcess:
    def poll(self):return None

class DesktopWorker(NativeProcess):
    def __init__(self,directory,*,timeout=60):
        directory=session_directory(directory)
        grant=regular_bytes(directory/"desktop.session",102)
        match=GRANT.fullmatch(grant)
        if match is None or match[1].decode()!=directory.name[5:]:raise ValueError("desktop grant identity")
        if type(timeout) is not int or not 1<=timeout<=1800:raise ValueError("desktop timeout")
        super().__init__(directory,NoOwnedProcess(),external=True,timeout=timeout)
        self.grant=grant;self.connected=False

    def wait(self,name,limit):
        deadline=time.monotonic()+self.timeout
        sharing=ReceiptRead()
        while True:
            path=self.directory/name
            if path.exists() or path.is_symlink():
                value=sharing.attempt(lambda:regular_bytes(path,limit))
                if value is not None:return value
            closed=self.directory/"desktop.closed"
            if name!="desktop.closed" and (closed.exists() or closed.is_symlink()):
                self.failed=True
                raise RuntimeError("desktop session ended; prepare and select a fresh session")
            if time.monotonic()>=deadline:
                self.failed=True
                raise TimeoutError("desktop receipt deadline")
            time.sleep(.02)

    def connect(self,bundle,archive,*,source_sha):
        metadata=verify(bundle,archive=archive,source_sha=source_sha)
        lines=self.wait("desktop.ready",16384).decode("utf-8").split("\n")
        build=host_build(metadata["commandline_version"])
        if len(lines)!=2 or lines[0]!="OBD1 "+self.nonce+" "+build:raise ValueError("desktop host/session identity mismatch")
        binary=Path(bundle)/"module"/metadata["module_binary"]
        loaded=Path(lines[1])
        if loaded.is_symlink() or not loaded.is_file() or loaded.resolve()!=binary.resolve(strict=True):
            raise ValueError("desktop loaded a different plugin; update the search path and restart Cinema 4D")
        self.identity=(metadata["sdk_sha256"],build,metadata["module_files"][metadata["module_binary"]])
        publish(self.directory/"desktop.claim",self.grant)
        self.connected=True
        if self.wait("desktop.accepted",37)!=b"OBD1 "+self.nonce.encode():raise ValueError("desktop claim correlation")
        return metadata

    def close(self):
        # Never enter the headless process termination path.
        with self.lock:
            try:
                if self.connected and not (self.directory/"desktop.closed").exists():
                    if not (self.directory/"desktop.stop").exists():publish(self.directory/"desktop.stop",self.grant)
                    prior=self.timeout;self.timeout=min(prior,2)
                    try:self.wait("desktop.closed",37)
                    finally:self.timeout=prior
            except (OSError,ValueError,RuntimeError,TimeoutError):pass
            finally:self.failed=True;self.connected=False;self.grant=b""

    def exchange_contextual(self,ident,receiver,arguments):
        with self.lock:
            closed=self.directory/"desktop.closed"
            if closed.exists() or closed.is_symlink():
                self.failed=True
                raise RuntimeError("desktop session ended; prepare and select a fresh session")
            return super().exchange_contextual(ident,receiver,arguments)

class DesktopBindings(ExternalSession):
    def __init__(self,worker):
        super().__init__(worker)
        self.previewed=False
        existing=self.rows;self.rows={}
        for row in desktop_rows():
            if row["method"]=="get_mg":
                template=next(r for r in existing.values() if r["method"]=="get_pos")
                item={**template,**row,"output_schema":{"type":"object","properties":{
                    "value":RESULT["matrix"]},"required":["value"],"additionalProperties":False}}
            else:item={**existing[row["id"]],**row}
            if row["method"]=="alloc_object":
                item["input_schema"]={**item["input_schema"],"properties":{
                    **item["input_schema"]["properties"],"arguments":{"type":"array",
                    "prefixItems":[{"type":"string","enum":list(OBJECT_TYPES)}],"minItems":1,"maxItems":1,"items":False}}}
                item["execution_constraint"]="Desktop allocation accepts reviewed nulls, cube/sphere/cylinder/torus primitives, cameras/lights, Osds generators, Ojoint and Oskin; insert or free before another edit."
            if row["method"] in ("alloc_material","alloc_tag"):
                symbol="Mmaterial" if row["method"]=="alloc_material" else "Ttexture"
                item["input_schema"]={**item["input_schema"],"properties":{
                    **item["input_schema"]["properties"],"arguments":{"type":"array",
                    "prefixItems":[{"type":"string","const":symbol} if row["method"]=="alloc_material" else {"type":"string","enum":list(TAG_TYPES)}],"minItems":1,"maxItems":1,"items":False}}}
            if row["method"]=="alloc_polygon":
                arguments={**item["input_schema"]["properties"]["arguments"]}
                prefix=list(arguments["prefixItems"])
                prefix[:2]=[{"type":"integer","minimum":3,"maximum":4096},{"type":"integer","minimum":1,"maximum":4096}]
                item["input_schema"]={**item["input_schema"],"properties":{**item["input_schema"]["properties"],
                    "arguments":{**arguments,"prefixItems":prefix}}}
            if row["method"] in ("first_track","alloc_track","insert_track"):
                item["input_schema"]={**item["input_schema"],"properties":{**item["input_schema"]["properties"],
                    "receiver_id":{"type":"string","pattern":"^"+self.namespace+r":e[1-9][0-9]{0,3}$"}}}
            if row["method"] in ("modeling_command","modeling_description"):
                props={**item["input_schema"]["properties"]}
                arguments={**props["arguments"]};prefix=list(arguments["prefixItems"])
                prefix[0]={"type":"string","enum":list(MODELING_COMMANDS)}
                props["arguments"]={**arguments,"prefixItems":prefix}
                item["input_schema"]={**item["input_schema"],"properties":props}
                item["native_command_policies"]=MODELING_COMMANDS
                item["execution_constraint"]=item.get("execution_constraint","")+" Desktop conversions preserve the source and return an owned detached root. Insert or free it before another edit. Insertion records one native root/subtree Undo; in-place writes record full object/substructure Undo."
            if row["method"] in GEOMETRY_WRITES:
                item["input_schema"]={**item["input_schema"],"properties":{**item["input_schema"]["properties"],
                    "receiver_id":{"type":"string","pattern":"^"+self.namespace+r":e[1-9][0-9]{0,3}$"}}}
            if row["method"] in ("track_move_key","track_delete_key"):
                props={**item["input_schema"]["properties"]};arguments={**props["arguments"]}
                prefix=list(arguments["prefixItems"]);prefix[0]=ARG["numeric_key"]
                props["arguments"]={**arguments,"prefixItems":prefix}
                item["input_schema"]={**item["input_schema"],"properties":props}
                item["execution_constraint"]=item.get("execution_constraint","")+" Desktop key edits require complete numeric snapshots on object/material tracks."
            if row["method"]=="save_copy":
                item["execution_constraint"]="Terminal workspace copy from a native clone, with independent load/readback. Does not rename or save the selected original document. Reconnect after saving."
            if row["method"]=="set_time":
                props={**item['input_schema']['properties']};arguments={**props['arguments']}
                props['arguments']={**arguments,'prefixItems':[{'type':'number','minimum':0,'maximum':240}]}
                item['input_schema']={**item['input_schema'],'properties':props}
                item["execution_constraint"]="Paused desktop preview only: integral frames 0-240 within the document range, FPS 1-240. Native SetTime and ExecutePasses update supported desktop objects/geometry and PSR/IK rigs plus single-child polygon Skin rigs with validated weights. Simulations and other object/tag types are rejected. After the first successful seek, only reads and further seeks are allowed. Reconnect before authored writes or verified save. Playhead changes have no scene Undo entry."
            if row["method"]=="cache_message":
                buttons=[s for s in ARG['description_button']['oneOf'] if s.get('type')=='object']
                properties={**item['input_schema']['properties']};arguments={**properties['arguments']};prefix=list(arguments['prefixItems']);prefix[1]={'oneOf':buttons}
                properties['arguments']={**arguments,'prefixItems':prefix};item['input_schema']={**item['input_schema'],'properties':properties}
                item['execution_constraint']="Only explicit PSR add/owned-remove/indexed-delete (including empty or repeated links) actions on a revalidated Constraint tag, with native tag CHANGE Undo and retained-state checks. No rigid-body bake/clear actions."
            if row["method"] in ("description_at","parameter_get","parameter_set"):
                properties={**item["input_schema"]["properties"]}
                properties["receiver_id"]={"type":"string","pattern":"^"+self.namespace+r":(e[1-9][0-9]{0,3}|t[0-9]{9})$"}
                arguments={**properties["arguments"]}
                prefix=list(arguments["prefixItems"])
                if row["method"]=="parameter_get":prefix[0]=ARG["desc_path"]
                if row["method"]=="parameter_set":
                    prefix[1]={"oneOf":[{"type":"object","properties":{"kind":{"const":kind},"value":PARAMETER_TYPES[kind]},
                        "required":["kind","value"],"additionalProperties":False}
                        for kind in ("bool","int32","real","vector","text")]+[
                        s for s in ARG['parameter_value']['oneOf'] if s.get('properties',{}).get('kind',{}).get('const') in
                        ('tag_parameter_edit','constraint_link_edit','constraint_reorder')]}
                properties["arguments"]={**arguments,"prefixItems":prefix}
                item["input_schema"]={**item["input_schema"],"properties":properties}
                item["execution_constraint"]="Visible supported object/material properties use scalar/vector/text writes. Constraint/IK tag properties require exact-prior tag_parameter_edit, constraint_link_edit or complete-row constraint_reorder. Native tag identity, types, enabling, dependency checks, readback and tag CHANGE Undo apply. No unguarded tag writes, other tag families, object link/container writes or render property receivers."
            item["desktop_lifecycle"]="Bound document only. Stop on document switch/close, manual scene edits or Undo. Attached writes have native Undo entries."
            self.rows[item["id"]]=item

    def prepare(self,ident,args):
        ident,args=super().prepare(ident,args)
        if self.rows[ident]["method"]=="alloc_object" and args["arguments"][0] not in OBJECT_TYPES:
            raise ValueError("unsupported desktop object type")
        method=self.rows[ident]["method"]
        values=args["arguments"]
        if self.previewed and self.rows[ident]['effect']=='write' and method!='set_time':raise ValueError('desktop preview requires a fresh session before authoring or save')
        if method=='set_time' and values[0]>240:raise ValueError('desktop preview time budget')
        if (method=="alloc_material" and values[0]!="Mmaterial") or (method=="alloc_tag" and values[0] not in TAG_TYPES):
            raise ValueError("unsupported desktop allocation type")
        if method=='cache_message' and (type(values[1]) is not dict or values[1].get('action') not in ('constraint_add_target','constraint_remove_target','constraint_delete_target')):
            raise ValueError('desktop messages require an explicit reviewed PSR action')
        if method in ("modeling_command","modeling_description") and values[0] not in MODELING_COMMANDS:
            raise ValueError("desktop modeling requires a reviewed command")
        if method in GEOMETRY_WRITES and not re.fullmatch(self.namespace+r":e[1-9][0-9]{0,3}",args["receiver_id"]):
            raise ValueError("desktop geometry write requires an attached object")
        if method in ("track_move_key","track_delete_key"):
            from host.cinema4d.curve_values import key_buffer
            key_buffer(values[0])
        if method=="alloc_polygon" and (values[0]>4096 or values[1]>4096):raise ValueError("desktop mesh budget")
        if method in ("first_track","alloc_track","insert_track") and not re.fullmatch(self.namespace+r":e[1-9][0-9]{0,3}",args["receiver_id"]):
            raise ValueError("desktop track requires an object/material")
        if method=="alloc_track" and type(values[0]) is dict and values[0]["component"] not in ("x","y","z"):
            raise ValueError("desktop track component")
        if method in ("description_at","parameter_get","parameter_set"):
            tag=re.fullmatch(self.namespace+r":t[0-9]{9}",args['receiver_id']) is not None
            if not tag and not re.fullmatch(self.namespace+r":e[1-9][0-9]{0,3}",args["receiver_id"]):
                raise ValueError("desktop property receiver requires an object/material or reviewed rig tag")
            if method=="parameter_get" and values[0]=="MULTIPASSOBJECT_TYPE":raise ValueError("desktop property path")
            allowed=('tag_parameter_edit','constraint_link_edit','constraint_reorder') if tag else ('bool','int32','real','vector','text')
            if method=="parameter_set" and values[1]["kind"] not in allowed:
                raise ValueError("unsupported desktop property value")
        return ident,args

    def invoke(self,ident,args):
        row=self.rows.get(ident)
        if row is None or row["method"]!="save_copy":
            result=super().invoke(ident,args)
            if row is not None and row['method']=='set_time' and result.get('status')=='verified':self.previewed=self.evaluated=True
            return result
        # Desktop scenes have no external-input file. Publish a desktop copy
        # receipt rather than inventing a headless input/checkpoint identity.
        ident,args=self.prepare(ident,args)
        receiver=self.receiver(row,args["receiver_id"])
        with self.worker.lock:
            try:
                status,result=self.worker.exchange_contextual(ident,receiver,[])
                if status!="verified" or len(result)!=1 or type(result[0]) is not bool or result[0] is not True:
                    raise RuntimeError("desktop native copy rejected")
                from host.cinema4d.native_checkpoints import digest,LIMIT
                path=self.worker.directory/"external-result.c4d"
                if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1:
                    raise ValueError("desktop copy receipt path")
                checksum=digest(path,LIMIT)
                artifact={"path":str(path),"sha256":checksum}
                receipt={"schema":1,"mode":"desktop_native_clone_copy","namespace":self.namespace,
                    "sequence":self.worker.sequence,"identity":list(self.worker.identity),
                    "scene_sha256":checksum,"native_save_reload_verified":True}
                publish(self.worker.directory/"desktop-artifact.json",json.dumps(receipt,sort_keys=True).encode())
                self.worker.scene=artifact;self.closed=True
                return {"status":"verified","result":{"value":True,"artifact":artifact}}
            except Exception:
                self.closed=True;self.worker.failed=True;raise

class DesktopSession:
    def __init__(self,worker):
        self.worker=worker;self.lock=worker.lock;self.discovery=DesktopBindings(worker)
    def invoke_discovery(self,ident,args):return self.discovery.invoke(ident,args)
    def close(self):self.worker.close()

@contextmanager
def attach(args):
    worker=DesktopWorker(args.session,timeout=args.startup_timeout)
    try:
        worker.connect(args.bundle,args.archive,source_sha=checkout_revision())
        worker.timeout=60
        yield worker,DesktopSession(worker)
    finally:worker.close()

async def smoke(args):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    from host.cinema4d.scene_mcp import GENERIC
    parameters=StdioServerParameters(command=sys.executable,args=["-m","host.cinema4d.desktop_mcp","serve",
        "--session",str(args.session),"--bundle",str(args.bundle),"--archive",str(args.archive),
        "--startup-timeout",str(args.startup_timeout)],cwd=str(ROOT))
    async with stdio_client(parameters) as (reader,writer):
        async with ClientSession(reader,writer) as client:
            await client.initialize()
            if {t.name for t in (await client.list_tools()).tools}!=GENERIC:raise RuntimeError("desktop MCP tool surface")
            result=await client.call_tool("search_capabilities",{"query":""})
            if result.isError:raise RuntimeError("desktop catalog search")
            rows={row["method"]:row for row in result.structuredContent["capabilities"]}
            async def call(method,receiver,*values):
                result=await client.call_tool("invoke_capability",{"capability_id":rows[method]["id"],
                    "arguments":{"receiver_id":receiver,"arguments":list(values)}})
                if result.isError:raise RuntimeError("desktop smoke native invocation failed: "+method)
                return result.structuredContent["result"]["value"]
            description=await client.call_tool("describe_capability",{"capability_id":rows["first_object"]["id"]})
            if description.isError:raise RuntimeError("desktop MCP description")
            document=description.structuredContent["input_schema"]["properties"]["receiver_id"]["const"]
            if getattr(args,'command',None) in ('timeline-smoke','skin-preview'):
                if args.command=='skin-preview':from host.cinema4d.desktop_skin import preview
                else:from host.cinema4d.desktop_rigging import preview
                report=await preview(call,document)
                report.update(execution_backend='native_cpp_desktop',document_remains_open=True)
                return report
            if getattr(args,"command",None) in ("bell-smoke","modeling-smoke","animation-smoke","conversion-smoke","skin-smoke","rigging-smoke"):
                if args.command=="bell-smoke":from host.cinema4d.desktop_bell import exercise
                elif args.command=="modeling-smoke":from host.cinema4d.desktop_modeling import exercise
                elif args.command=="animation-smoke":from host.cinema4d.desktop_animation import exercise
                elif args.command=='conversion-smoke':from host.cinema4d.desktop_conversion import exercise
                elif args.command=='skin-smoke':from host.cinema4d.desktop_skin import exercise
                else:from host.cinema4d.desktop_rigging import exercise
                report=await exercise(call,document)
                saved=await client.call_tool("invoke_capability",{"capability_id":rows["save_copy"]["id"],
                    "arguments":{"receiver_id":document,"arguments":[]}})
                if saved.isError or saved.structuredContent["result"]["value"] is not True:
                    raise RuntimeError("desktop smoke native save/reload failed")
                report.update(artifact=saved.structuredContent["result"]["artifact"],
                    native_save_reload_verified=True,execution_backend="native_cpp_desktop",document_remains_open=True)
                return report
            group=await call("alloc_object",document,"Onull")
            group=await call("insert_object",document,group,None,None,False,True)
            await call("set_name",group,"OmniBridge Live Demo",True)
            cube=await call("alloc_object",document,"Ocube")
            cube=await call("insert_object",document,cube,group,None,False,True)
            edits=[("set_name",cube,["OmniBridge Live Cube",True]),("set_pos",group,[[40.,0.,0.]]),
                   ("set_pos",cube,[[-272.,100.,0.]])]
            result=await client.call_tool("invoke_batch",{"calls":[{"capability_id":rows[method]["id"],
                "arguments":{"receiver_id":receiver,"arguments":values}} for method,receiver,values in edits]})
            if result.isError or not result.structuredContent.get("completed"):raise RuntimeError("desktop MCP batch")
            local=await call("get_pos",cube)
            absolute=await call("abs_pos",cube)
            world=(await call("get_mg",cube))[:3]
            name=await call("get_name",cube)
            if local!=[-272.,100.,0.] or absolute!=local or world!=[-232.,100.,0.] or name!="OmniBridge Live Cube":
                raise RuntimeError("desktop visible scene readback mismatch")
            report={"verified":True,"cube_id":cube,"position":local,"world_position":world,
                    "document_remains_open":True,"execution_backend":"native_cpp_desktop"}
            if getattr(args,"command",None)=="authoring-smoke":
                from host.cinema4d.desktop_authoring import exercise
                report["authoring"]=await exercise(call,document,group,cube)
            return report

def lifecycle_check(directory,timeout=60):
    """Observe a native close and verify that the local client cannot dispatch.

    The operator supplies the UI action (switch/close/edit/Undo/Stop). A closed
    receipt alone does not identify which UI action caused the revocation.
    """
    worker=DesktopWorker(directory,timeout=timeout)
    receipt=worker.wait("desktop.closed",37)
    if receipt!=("OBD1 "+worker.nonce).encode("ascii"):
        raise ValueError("desktop close receipt identity")
    requests=set(worker.directory.glob("*.request"))
    method=next(row for row in desktop_rows() if row["method"]=="set_pos")
    try:
        worker.exchange_contextual(method["id"],1,[[0.,0.,0.]])
    except RuntimeError:
        if not worker.failed:raise
    else:raise RuntimeError("closed desktop session accepted a write")
    if set(worker.directory.glob("*.request"))!=requests:
        raise RuntimeError("closed desktop session dispatched a write")
    return {"verified":True,"session_closed":True,"writes_blocked_before_dispatch":True,
            "trigger":"operator_action","document_remains_unowned":True}

def main():
    parser=argparse.ArgumentParser(description="Prepare or attach a local Cinema 4D desktop MCP session")
    commands=parser.add_subparsers(dest="command",required=True)
    prepare_parser=commands.add_parser("prepare")
    prepare_parser.add_argument("--workspace",type=Path,required=True)
    lifecycle=commands.add_parser("lifecycle-check")
    lifecycle.add_argument("--session",type=Path,required=True)
    lifecycle.add_argument("--timeout",type=int,default=60)
    for name in ("serve","smoke","authoring-smoke","bell-smoke","modeling-smoke","animation-smoke","conversion-smoke","skin-smoke","rigging-smoke","timeline-smoke","skin-preview"):
        sub=commands.add_parser(name)
        sub.add_argument("--session",type=Path,required=True)
        sub.add_argument("--bundle",type=Path,required=True)
        sub.add_argument("--archive",type=Path,required=True)
        sub.add_argument("--startup-timeout",type=int,default=600)
    args=parser.parse_args()
    if args.command=="prepare":
        directory=prepare(args.workspace)
        print(json.dumps({"session":str(directory),"select_in_cinema4d":str(directory/"desktop.session")}))
    elif args.command=="lifecycle-check":
        print(json.dumps({"stage":"waiting_for_session_close"}),flush=True)
        print(json.dumps(lifecycle_check(args.session,args.timeout)))
    elif args.command in ("smoke","authoring-smoke","bell-smoke","modeling-smoke","animation-smoke","conversion-smoke","skin-smoke","rigging-smoke","timeline-smoke","skin-preview"):print(json.dumps(asyncio.run(smoke(args))))
    else:
        from mcp.server.fastmcp import FastMCP
        from host.cinema4d.scene_mcp import register
        from capability_registry.scene_catalog import load_manifest
        with attach(args) as (worker,session):
            manifest=load_manifest(args.bundle/"scene-catalog.json",args.archive)
            server=FastMCP("OmniBridge Cinema 4D desktop")
            register(server,session,manifest,namespace=worker.namespace,start_sequence=0,
                     enabled_opcodes=[],discovery=session.discovery)
            server.run(transport="stdio")

if __name__=="__main__":main()
