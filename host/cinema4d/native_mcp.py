"""C++-only Cinema 4D scene execution via the existing generic MCP tools.

Ordinary CPython is an external protocol client; it never imports the
Cinema 4D Python SDK, runs c4dpy or manipulates native scene objects.
The separately licensed Commandline.exe process loads the C++ plugin.
This local acceptance path is not production admission.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from threading import RLock
import time

from capability_registry.scene_catalog import load_manifest,lab_catalog
from host.cinema4d import rpc_lab as rpc
from host.cinema4d.native_wire import managed_request,managed_response
from host.cinema4d.scene_owner import SceneOwner

def enabled_opcodes(manifest):
    # These two legacy contracts depended on host-side Python SDK calls.
    # Never expose them until their complete native semantics are ported.
    return frozenset(r["opcode"] for r in lab_catalog(manifest) if r["opcode"] not in (10,36))

def publish(path,data):
    temporary=path.with_suffix(path.suffix+".tmp")
    if path.exists() or path.is_symlink():raise ValueError("native file already published")
    with temporary.open("xb") as stream:stream.write(data)
    temporary.rename(path)

class NativeProcess:
    def __init__(self,directory,process,*,timeout=60):
        self.directory=Path(directory)
        if not re.fullmatch(r"omni-[a-f0-9]{32}",self.directory.name):
            raise ValueError("invalid native workspace")
        self.nonce=self.directory.name[5:]
        self.process=process;self.timeout=timeout;self.sequence=0;self.failed=False
        self.lock=RLock()
    def wait(self,name,limit):
        path=self.directory/name
        deadline=time.monotonic()+self.timeout
        while True:
            if path.is_symlink():raise RuntimeError("invalid native receipt")
            if path.is_file():
                with path.open("rb") as stream:data=stream.read(limit+1)
                if not data or len(data)>limit:raise RuntimeError("native receipt size")
                return data
            if self.process.poll() is not None:raise RuntimeError("native process stopped without receipt")
            if time.monotonic()>=deadline:raise TimeoutError("native receipt deadline")
            time.sleep(.02)
    def ready(self):
        data=self.wait("ready",128).decode("ascii")
        match=re.fullmatch("OBN1 "+self.nonce+r" ([1-9][0-9]{0,15})",data)
        if match is None:raise RuntimeError("native startup identity mismatch")
        return match.group(1)
    def execute(self,raw):
        with self.lock:
            if self.failed:raise RuntimeError("native worker unavailable")
            seq=self.sequence+1
            op=rpc.scene_validate(raw,seq)
            if op in (10,36):raise ValueError("legacy host-dependent operation not ported")
            native=managed_request(raw,rpc.__dict__)
            self.sequence=seq
            try:
                publish(self.directory/(str(seq)+".request"),native)
                response=self.wait(str(seq)+".response",512)
                result=managed_response(raw,native,response,rpc.__dict__)
                rpc.scene_response(raw,result)
                return result
            except Exception:
                self.failed=True
                raise
    def close(self):
        with self.lock:
            if self.process.poll() is not None:return
            try:
                if not self.failed:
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
        self.worker=worker;self.lock=worker.lock
        self.owner=SceneOwner(worker.execute,manifest,identity)
    def exchange(self,raw):
        return self.owner.execute(raw),None
    def close(self):self.worker.close()

def main():
    parser=argparse.ArgumentParser(description="Native-only isolated OmniBridge MCP lab")
    parser.add_argument("--commandline",type=Path,required=True)
    parser.add_argument("--module",type=Path,required=True)
    parser.add_argument("--catalog",type=Path,required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--workspace",type=Path,required=True)
    args=parser.parse_args()
    # No credential forwarding, no automatic activation, no c4dpy fallback.
    exe=args.commandline.resolve(strict=True)
    if exe.name.lower()!="commandline.exe" or not exe.is_file():raise ValueError("dedicated Commandline.exe required")
    module=args.module.resolve(strict=True)
    binaries=list(module.rglob("omnibridge_probe*.xdl64"))
    if len(binaries)!=1 or binaries[0].is_symlink():raise ValueError("unique native plugin binary required")
    with binaries[0].open("rb") as stream:binary_hash=hashlib.file_digest(stream,"sha256").hexdigest()
    manifest=load_manifest(args.catalog,args.archive)
    workspace=args.workspace.resolve(strict=True)
    directory=workspace/("omni-"+secrets.token_hex(16))
    directory.mkdir(mode=0o700)
    # Narrow argv on Windows is supported only for ASCII workspace paths.
    if not str(directory).isascii():raise ValueError("ASCII native workspace required")
    env={**os.environ,"g_additionalModulePath":str(module)}
    with tempfile.TemporaryFile() as log:
        process=subprocess.Popen([str(exe),"-omnibridge-native-lab",str(directory)],env=env,
            stdin=subprocess.DEVNULL,stdout=log,stderr=log)
        worker=NativeProcess(directory,process)
        try:
            version=worker.ready()
            # Build identity here is a local input hash, not proof that an
            # installed binary passed the cumulative licensed acceptance.
            identity=(manifest["sdk_archive_sha256"],version,binary_hash)
            from mcp.server.fastmcp import FastMCP
            from host.cinema4d.scene_mcp import register
            server=FastMCP("OmniBridge native-only acceptance")
            session=Session(worker,manifest,identity)
            register(server,session,manifest,namespace=worker.nonce,enabled_opcodes=enabled_opcodes(manifest))
            server.run(transport="stdio")
        finally:
            worker.close()
if __name__=="__main__":main()
