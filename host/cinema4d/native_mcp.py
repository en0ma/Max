"""C++-only Cinema 4D scene execution via the existing generic MCP tools.

Ordinary CPython is an external protocol client; it never imports the
Cinema 4D Python SDK, runs c4dpy or manipulates native scene objects.
The separately licensed Commandline.exe process loads the C++ plugin.
This local acceptance path is not production admission.
"""
import argparse
from contextlib import contextmanager
import json
import sys
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
from threading import RLock
import time

from capability_registry.scene_catalog import load_manifest,lab_catalog
from host.cinema4d import rpc_lab as rpc
from host.cinema4d.native_wire import managed_request,managed_response,encode_request,decode_result,MAX_RESPONSE
from host.cinema4d.scene_owner import SceneOwner
from host.cinema4d.receipt_reads import ReceiptRead

def enabled_opcodes(manifest):
    return frozenset(r["opcode"] for r in lab_catalog(manifest))

def publish(path,data):
    temporary=path.with_suffix(path.suffix+".tmp")
    if path.exists() or path.is_symlink():raise ValueError("native file already published")
    with temporary.open("xb") as stream:stream.write(data)
    temporary.rename(path)

class NativeProcess:
    def __init__(self,directory,process,*,timeout=60,checkpoint=None,external=False):
        self.directory=Path(directory)
        if not re.fullmatch(r"omni-[a-f0-9]{32}",self.directory.name):
            raise ValueError("invalid native workspace")
        self.nonce=self.directory.name[5:]
        self.process=process;self.timeout=timeout;self.checkpoint=checkpoint;self.identity=None
        self.namespace=checkpoint["namespace"] if checkpoint else self.nonce
        self.external=external;self.graph_available=False;self.discovery_marker=None
        self.runtime_inventory=None
        self.sequence=checkpoint["sequence"] if checkpoint else 0;self.failed=False
        self.lock=RLock();self.preview=None;self.scene=None
    def wait(self,name,limit):
        path=self.directory/name
        deadline=time.monotonic()+self.timeout
        sharing=ReceiptRead()
        def read():
            with path.open("rb") as stream:return stream.read(limit+1)
        while True:
            if path.is_symlink():raise RuntimeError("invalid native receipt")
            if path.is_file():
                data=sharing.attempt(read)
                if data is not None:
                    if not data or len(data)>limit:raise RuntimeError("native receipt size")
                    return data
            if self.process.poll() is not None:raise RuntimeError("native process stopped without receipt")
            if time.monotonic()>=deadline:raise TimeoutError("native receipt deadline")
            time.sleep(.02)
    def ready(self):
        data=self.wait("ready",128).decode("ascii")
        match=re.fullmatch("OBN1 "+self.nonce+r" ([1-9][0-9]{0,15}) (0|[1-9][0-9]{0,3})(?: G([01]))?(?: D([0-9a-f]{64}))?",data)
        if match is None or int(match.group(2))!=self.sequence or (self.checkpoint and match.group(1)!=self.checkpoint["identity"][1]):
            raise RuntimeError("native startup identity mismatch")
        if self.external!=(match.group(3) is not None):raise RuntimeError("native document mode mismatch")
        self.graph_available=match.group(3)=="1"
        self.discovery_marker=match.group(4)
        return match.group(1)
    def execute(self,raw):
        with self.lock:
            if self.failed:raise RuntimeError("native worker unavailable")
            seq=self.sequence+1
            op=rpc.scene_validate(raw,seq)
            native=managed_request(raw,rpc.__dict__)
            self.sequence=seq
            try:
                publish(self.directory/(str(seq)+".request"),native)
                response=self.wait(str(seq)+".response",512)
                result=managed_response(raw,native,response,rpc.__dict__)
                status,values=rpc.scene_response(raw,result)
                self.preview=None
                if not status and op==36:
                    from host.cinema4d.preview import png_bytes_receipt,MAX_PNG_BYTES
                    path=self.directory/(str(seq)+".png")
                    if path.is_symlink() or not path.is_file():raise RuntimeError("missing native preview")
                    with path.open("rb") as stream:self.preview=stream.read(MAX_PNG_BYTES+1)
                    png_bytes_receipt(self.preview,values[0],values[1])
                if not status and op==10:
                    path=self.directory/"scene.c4d"
                    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=512*1024*1024:
                        raise RuntimeError("missing native verified scene")
                    with path.open("rb") as stream:sha=hashlib.file_digest(stream,"sha256").hexdigest()
                    self.scene={"sha256":sha,"path":str(path)}
                    if self.identity is not None:
                        from host.cinema4d.native_checkpoints import publish as publish_checkpoint
                        publish_checkpoint(self.directory,self.identity,self.namespace,seq)
                        self.scene["checkpoint"]=str(self.directory/"checkpoint.json")
                return result
            except Exception:
                self.failed=True
                raise
    def exchange_contextual(self,ident,receiver,arguments):
        with self.lock:
            if self.failed or self.scene is not None:raise RuntimeError("native worker unavailable")
            seq=self.sequence+1
            if seq>=rpc.SCENE_MAX:raise ValueError("reserve native save sequence")
            raw=encode_request(seq,ident,receiver,arguments)
            self.sequence=seq
            try:
                publish(self.directory/(str(seq)+".request"),raw)
                response=self.wait(str(seq)+".response",MAX_RESPONSE)
                try:return "verified",decode_result(raw,response)
                except RuntimeError as exc:
                    from host.cinema4d.acceptance_diagnostics import native_stage
                    diagnostic=self.directory/(str(seq)+".diagnostic")
                    try:
                        if not diagnostic.is_symlink():
                            with diagnostic.open("rb") as stream:
                                stage=native_stage(stream.read(161),self.nonce,seq)
                            if stage is not None:exc.native_stage=stage
                    except OSError:
                        pass  # Diagnostics never replace the original failure.
                    if response[28] in (2,3):return "invalid_arguments",[]
                    raise
            except Exception:
                self.failed=True
                raise
    def close(self):
        with self.lock:
            if self.process.poll() is not None:return
            try:
                if not self.failed:
                    if not (self.directory/"closed").exists() and self.scene is None:
                        publish(self.directory/"stop",self.nonce.encode("ascii"))
                    if self.wait("closed",128)!=("OBN1 "+self.nonce).encode("ascii"):
                        raise RuntimeError("native shutdown correlation")
                # The vendor process can continue its own command-line
                # handling after our plugin returns. Own the process lifetime.
            finally:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:self.process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.process.kill();self.process.wait(timeout=5)
                self.failed=True

class Session:
    def __init__(self,worker,manifest,identity):
        self.worker=worker;self.lock=worker.lock;self.manifest=manifest;self.identity=identity
        self.owner=SceneOwner(worker.execute,manifest,identity,start_sequence=worker.sequence)
    def exchange(self,raw):
        result=self.owner.execute(raw)
        return result,self.worker.preview
    def invoke_discovery(self,ident,args):
        result=self.discovery.invoke(ident,args)
        self.owner.dispatcher.close_session(self.owner.session)
        self.owner=SceneOwner(self.worker.execute,self.manifest,self.identity,start_sequence=self.worker.sequence)
        return result
    def close(self):self.worker.close()

@contextmanager
def launch(args):
    # Trusted local invocation on a dedicated, already licensed host.
    if not args.confirm_authorized_host:raise ValueError("explicit authorized host confirmation required")
    exe=args.commandline.resolve(strict=True)
    if exe.name.lower()!="commandline.exe" or not exe.is_file():raise ValueError("dedicated Commandline.exe required")
    module=args.module.resolve(strict=True)
    binaries=list(module.rglob("omnibridge_probe*.xdl64"))
    if len(binaries)!=1 or binaries[0].is_symlink():raise ValueError("unique native plugin binary required")
    with binaries[0].open("rb") as stream:binary_hash=hashlib.file_digest(stream,"sha256").hexdigest()
    manifest=load_manifest(args.catalog,args.archive)
    workspace=args.workspace.resolve(strict=True)
    directory=workspace/("omni-"+secrets.token_hex(16))
    if not str(directory).isascii():raise ValueError("ASCII native workspace required")
    directory.mkdir(mode=0o700)
    checkpoint=None
    if getattr(args,"resume",None) is not None:
        from host.cinema4d.native_checkpoints import load,stage
        checkpoint=load(args.resume,manifest["sdk_archive_sha256"],binary_hash)
        stage(args.resume,directory,checkpoint)
    if getattr(args,"input",None) is not None:
        if checkpoint is not None:raise ValueError("external input and managed resume are exclusive")
        source=args.input
        if source.is_symlink() or source.suffix.lower()!=".c4d" or not source.is_file() or not 0<source.stat().st_size<=512*1024*1024:
            raise ValueError("trusted local C4D input required")
        with source.open("rb") as src,(directory/"external-input.c4d").open("xb") as dst:
            shutil.copyfileobj(src,dst,1024*1024)
        from host.cinema4d.native_checkpoints import digest
        if digest(source,512*1024*1024)!=digest(directory/"external-input.c4d",512*1024*1024):raise ValueError("external input changed during staging")
    if getattr(args,"modeling_reference",False) and getattr(args,"input",None) is not None:
        (directory/"reference.request").touch(exist_ok=False)
    if getattr(args,"compare_modeling",False) and getattr(args,"input",None) is not None:
        (directory/"compare.request").touch(exist_ok=False)
    env={**rpc.child_environment(os.environ),"g_additionalModulePath":str(module)}
    with tempfile.TemporaryFile() as log:
        inventory=bool(getattr(args,"runtime_inventory",False))
        mode="-omnibridge-native-inventory" if inventory else "-omnibridge-native-lab"
        process=subprocess.Popen([str(exe),mode,str(directory)],env=env,
            stdin=subprocess.DEVNULL,stdout=log,stderr=log)
        worker=NativeProcess(directory,process,checkpoint=checkpoint,external=getattr(args,"input",None) is not None)
        try:
            timeout=getattr(args,"startup_timeout",60)
            if type(timeout) is not int or not 1<=timeout<=1800:raise ValueError("native startup timeout")
            worker.timeout=timeout
            try:
                version=worker.ready()
                if inventory:
                    from host.cinema4d.runtime_inventory import parse,MAX_BYTES
                    worker.runtime_inventory=parse(worker.wait("runtime-inventory.private",MAX_BYTES),worker.nonce,version)
            except BaseException:
                worker.failed=True
                raise
            worker.timeout=60
            worker.identity=(manifest["sdk_archive_sha256"],version,binary_hash)
            yield worker,manifest,worker.identity
        finally:
            worker.close()

def optional_acceptance(args,managed,identity,directory,*,runners=None):
    requested=[name for name in ("rigging","fields","render","skin","rig_controls") if getattr(args,name+"_acceptance",False)]
    if not requested:return None
    if not managed.get("verified") or not managed.get("scene"):raise ValueError("optional scenarios require a verified managed scene")
    if runners is None:
        from host.cinema4d.native_rigging_acceptance import run_rigging
        from host.cinema4d.native_skin_acceptance import run_skin
        from host.cinema4d.native_rig_controls_acceptance import run_rig_controls
        from host.cinema4d.native_field_render_acceptance import run_scenario
        runners={"rigging":run_rigging,
                 "fields":lambda a,s,i:run_scenario(a,s,i,"fields"),
                 "render":lambda a,s,i:run_scenario(a,s,i,"render"),"skin":run_skin,"rig_controls":run_rig_controls}
    source=Path(managed["scene"]["path"])
    results={}
    for name in requested:
        print(json.dumps({"scenario":name,"stage":"starting"}),flush=True)
        try:
            result=runners[name](args,source,identity)
            proof={"rigging":"staged_maps_verified","skin":"deformation_verified","rig_controls":"evaluation_verified"}.get(name,"edits_verified")
            if (type(result) is not dict or result.get(proof) is not True or
                    result.get("fresh_process_reopen_verified") is not True or result.get("verified",True) is not True or
                    type(result.get("scene_sha256")) is not str or not re.fullmatch(r"[0-9a-f]{64}",result["scene_sha256"])):
                raise RuntimeError("optional scenario receipt incomplete")
            result={**result,"verified":True}
        except Exception as exc:
            result={"verified":False,"error_type":rpc.error_type(exc)}
            from host.cinema4d.acceptance_diagnostics import AcceptanceFailure,NATIVE_STAGES,SCENARIO_CHECKS
            if isinstance(exc,AcceptanceFailure):result["error_type"]="RuntimeError"
            stage=getattr(exc,"native_stage",None)
            if type(stage) is str and stage in NATIVE_STAGES:result["native_stage"]=stage
            check=getattr(exc,"acceptance_check",None)
            if type(check) is str and check in SCENARIO_CHECKS:result["acceptance_check"]=check
            case=getattr(exc,"acceptance_case",None)
            if case in ("translation","rotation_blend","scale_blend","constraint","multi_constraint","target_editing","target_delete","target_empty","target_duplicate","ik","fk","blend_quarter","blend","blend_three_quarters","ik3d","ik_branch","ik_deep_branch","ik_long"):result["acceptance_case"]=case
            from capability_registry.external import rows as external_rows
            method=getattr(exc,"native_method",None)
            if type(method) is str and method in {r["method"] for r in external_rows()}:result["native_method"]=method
            # Export only the native wire's fixed rejection status, never an
            # arbitrary exception message or private SDK diagnostics.
            rejected=re.fullmatch(r"native typed call rejected: ([1-4])",str(exc))
            if rejected:result["native_status"]=int(rejected[1])
            detail=getattr(exc,"native_transfer",None)
            if (type(detail) is dict and set(detail)=={"method","page","pages","sequence"} and
                    type(detail["method"]) is str and detail["method"] in ("alloc_polygon","resize_polygon") and
                    all(type(detail[k]) is int for k in ("page","pages","sequence")) and
                    1<=detail["page"]<=detail["pages"]<rpc.SCENE_MAX and 1<=detail["sequence"]<rpc.SCENE_MAX):
                result["native_transfer"]=detail
        results[name]=result
        publish(Path(directory)/(name+"-acceptance.json"),json.dumps(result,indent=2).encode("utf-8"))
        print(json.dumps({name:result}),flush=True)
    summary={"verified":all(r["verified"] for r in results.values()),"managed_verified":True,
             "requested":requested,"scenarios":results,"execution_backend":"native_cpp"}
    publish(Path(directory)/"optional-acceptance.json",json.dumps(summary,indent=2).encode("utf-8"))
    print(json.dumps({"optional_acceptance":summary}),flush=True)
    return summary

def main():
    parser=argparse.ArgumentParser(description="Native-only isolated OmniBridge MCP lab")
    parser.add_argument("--commandline",type=Path,required=True)
    parser.add_argument("--module",type=Path,required=True)
    parser.add_argument("--catalog",type=Path,required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--confirm-authorized-host",action="store_true")
    parser.add_argument("--startup-timeout",type=int,default=60,help="Seconds to wait for native startup (1..1800)")
    parser.add_argument("--input",type=Path,help="Trusted local C4D document; edit a staged copy only")
    parser.add_argument("--resume",type=Path,help="Trusted local native checkpoint directory")
    parser.add_argument("--runtime-inventory",action="store_true",help="Observe public registered commands and aggregate native reflection at startup")
    parser.add_argument("--contextual",action="store_true",help="Opt in to reviewed timeline/cache SDK signatures")
    parser.add_argument("--discovery-object-evidence",type=Path)
    parser.add_argument("--discovery-link-evidence",type=Path)
    parser.add_argument("--discovery-reviews",type=Path,help="Trusted local binary-bound native signature review manifest")
    parser.add_argument("--acceptance",action="store_true",help="Run existing managed MCP conformance instead of serving stdio")
    parser.add_argument("--rigging-acceptance",action="store_true",help="After managed acceptance, verify staged joint maps and fresh-process reopen")
    parser.add_argument("--fields-acceptance",action="store_true",help="Verify native field-tree edits and fresh-process reopen")
    parser.add_argument("--render-acceptance",action="store_true",help="Verify nested multipass edits and fresh-process reopen")
    parser.add_argument("--skin-acceptance",action="store_true",help="Verify native bind pose and Skin cache deformation across fresh processes")
    parser.add_argument("--rig-controls-acceptance",action="store_true",help="Verify PSR following, native IK goal tracking and an FK control across fresh processes")
    args=parser.parse_args()
    if args.skin_acceptance and not args.acceptance:parser.error("skin acceptance requires --acceptance")
    if args.rig_controls_acceptance and not args.acceptance:parser.error("rig controls acceptance requires --acceptance")
    if args.rigging_acceptance and not args.acceptance:parser.error("rigging acceptance requires --acceptance")
    if (args.fields_acceptance or args.render_acceptance) and not args.acceptance:parser.error("field/render acceptance requires --acceptance")
    if args.acceptance and (args.resume or args.input):parser.error("fresh scene required for acceptance")
    if args.input and (args.resume or args.contextual):parser.error("external input is its own native document scope")
    discovery_files=(args.discovery_object_evidence,args.discovery_link_evidence,args.discovery_reviews)
    if any(discovery_files) and (not all(discovery_files) or args.acceptance):
        parser.error("three discovery evidence files required for native discovery installation")
    with launch(args) as (worker,manifest,identity):
        if args.acceptance:
            report=rpc.run_exchange(worker.execute,sys.executable,
                mcp_info={"host":"Cinema 4D","version":identity[1],"pid":worker.process.pid},
                scene=True,scene_catalog=manifest,scene_identity=identity,preview_bytes=lambda:worker.preview)
            report["execution_backend"]="native_cpp"
            report["acceptance_scope"]="managed"
            report["scene"]=worker.scene
            report["verified"]=bool(report.get("verified") and worker.scene)
            (worker.directory/"acceptance.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            print(json.dumps(report))
            if not report["verified"]:raise SystemExit(1)
        else:
            from mcp.server.fastmcp import FastMCP
            from host.cinema4d.scene_mcp import register
            server=FastMCP("OmniBridge native-only acceptance")
            session=Session(worker,manifest,identity)
            discovery=None
            if args.input:
                from host.cinema4d.external_session import ExternalSession
                discovery=ExternalSession(worker)
                if all(discovery_files):
                    from host.cinema4d.native_discovery_session import NativeDiscoverySession,read_evidence
                    from host.cinema4d.combined_discovery import CombinedDiscovery
                    generated=NativeDiscoverySession(worker,args.archive,*(read_evidence(p) for p in discovery_files))
                    discovery=CombinedDiscovery(discovery,generated)
                session.discovery=discovery
            elif all(discovery_files):
                from host.cinema4d.native_discovery_session import NativeDiscoverySession,read_evidence
                discovery=NativeDiscoverySession(worker,args.archive,*(read_evidence(p) for p in discovery_files))
                if args.contextual:
                    from host.cinema4d.contextual_session import ContextualSession
                    from host.cinema4d.combined_discovery import CombinedDiscovery
                    discovery=CombinedDiscovery(ContextualSession(worker),discovery)
                session.discovery=discovery
            elif args.contextual:
                from host.cinema4d.contextual_session import ContextualSession
                discovery=ContextualSession(worker)
                session.discovery=discovery
            register(server,session,manifest,start_sequence=worker.sequence,namespace=worker.namespace,enabled_opcodes=[] if args.input else enabled_opcodes(manifest),discovery=discovery,runtime_inventory=worker.runtime_inventory)
            server.run(transport="stdio")
    if args.acceptance:
        optional=optional_acceptance(args,report,identity,worker.directory)
        if optional is not None and not optional["verified"]:raise SystemExit(1)
if __name__=="__main__":main()
