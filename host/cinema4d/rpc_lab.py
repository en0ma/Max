"""One-shot authenticated localhost RPC lab. Not a production network service."""
import hmac
import json
import math
import os
from pathlib import Path
import queue
import secrets
import socket
import struct
import subprocess
import sys
import threading
import tempfile
import time
from concurrent.futures import Future

REQ=struct.Struct("<4sII6I")
RES=struct.Struct("<4sII3I")
MAGIC=b"OB01"
LIMIT=12
ENV_KEYS={"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","SYSTEMDRIVE","HOME","USERPROFILE",
          "LD_LIBRARY_PATH","COMSPEC","PATHEXT","APPDATA","LOCALAPPDATA","PROGRAMDATA",
          "PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","COMMONPROGRAMFILES",
          "COMMONPROGRAMFILES(X86)","HOMEDRIVE","HOMEPATH","ALLUSERSPROFILE","USERNAME",
          "PROCESSOR_ARCHITECTURE","NUMBER_OF_PROCESSORS","OS"}
STAGES={"configuration","sdk_import","stdio_connect","initialize","list_tools","host_info",
        "capabilities","invalid_arguments","native_read","native_write","replay_rejection",
        "session_close","complete","raw_client","city_generate","scene_compose","scene_catalog","scene_create","scene_transform","scene_save"}
ERROR_TYPES={"RuntimeError","ValueError","TypeError","AttributeError","ImportError",
             "ModuleNotFoundError","OSError","FileNotFoundError","PermissionError",
             "TimeoutError","EOFError","ConnectionError","ConnectionResetError",
             "BrokenPipeError","ExceptionGroup","ValidationError","McpError",
             "JSONDecodeError","CancelledError","AssertionError","OtherException"}
SERVER_STAGES={"handler_enter","exchange_enter","frame_encode","socket_connect","socket_send","handler_return"}
TOOL_ERRORS={"validation","unexpected_keyword","name_error","attribute_error","missing_argument","not_found","tool_error","missing_structured_result"}
BROKER_STAGES={"listen","reject_auth","accept_auth","read_batch","owner_dispatch","respond","complete"}

def child_environment(source):
    return {k:v for k,v in source.items() if k.upper() in ENV_KEYS}

def error_type(exc):
    name=type(exc).__name__
    return name if name in ERROR_TYPES else "OtherException"

def child_diagnostics(raw):
    report={"client_stage":None,"client_error_type":None}
    for line in raw.splitlines():
        if line.startswith(b"OMNI_STAGE "):
            stage=line[len(b"OMNI_STAGE "):].decode("ascii",errors="ignore")
            if stage in STAGES: report["client_stage"]=stage
        elif line.startswith(b"OMNI_ERROR "):
            name=line[len(b"OMNI_ERROR "):].decode("ascii",errors="ignore")
            if name in ERROR_TYPES: report["client_error_type"]=name
        elif line.startswith(b"OMNI_SERVER_STAGE "):
            stage=line[len(b"OMNI_SERVER_STAGE "):].decode("ascii",errors="ignore")
            if stage in SERVER_STAGES: report["server_stage"]=stage
        elif line.startswith(b"OMNI_SERVER_ERROR "):
            name=line[len(b"OMNI_SERVER_ERROR "):].decode("ascii",errors="ignore")
            if name in ERROR_TYPES: report["server_error_type"]=name
        elif line.startswith(b"OMNI_TOOL_ERROR "):
            name=line[len(b"OMNI_TOOL_ERROR "):].decode("ascii",errors="ignore")
            if name in TOOL_ERRORS: report["tool_error_category"]=name
    return report


def recv_exact(sock,n):
    out=bytearray()
    while len(out)<n:
        part=sock.recv(n-len(out))
        if not part: raise EOFError("short frame")
        out.extend(part)
    return bytes(out)

def read(seq):
    return REQ.pack(MAGIC,seq,1,0,0,0,0,0,0)

def dims(v):
    return len(v)==3 and all(type(x) is int and 1<=x<=10000 for x in v)

def validate_batch(raw,index):
    if len(raw)!=(index+1)*REQ.size: raise ValueError("batch length")
    if index==0:
        if raw!=read(1): raise ValueError("read only")
    else:
        magic,seq,op,*values=REQ.unpack(raw[:REQ.size])
        if (magic,seq,op)!=(MAGIC,1,2) or not dims(values[:3]) or not dims(values[3:]) or raw[REQ.size:]!=read(2):
            raise ValueError("invalid write batch")

def parse_response(raw,count):
    if len(raw)!=count*RES.size: raise ValueError("response length")
    result=[]
    for i,(magic,seq,status,*value) in enumerate(RES.iter_unpack(raw),1):
        if magic!=MAGIC or seq!=i or status!=0 or not dims(value):
            raise ValueError("native response rejected")
        result.append(tuple(value))
    return result

def client(port,token):
    with socket.create_connection(("127.0.0.1",port),timeout=LIMIT) as sock:
        sock.sendall(bytes([token[0]^1])+token[1:])
        if recv_exact(sock,1)!=b"\0": raise ValueError("invalid token accepted")
    with socket.create_connection(("127.0.0.1",port),timeout=LIMIT) as sock:
        sock.sendall(token)
        if recv_exact(sock,1)!=b"\1": raise ValueError("valid token rejected")
        sock.sendall(read(1))
        before=parse_response(recv_exact(sock,RES.size),1)[0]
        desired=tuple(secrets.randbelow(900)+101 for _ in range(3))
        if desired==before: desired=(1,2,3) if before!=(1,2,3) else (4,5,6)
        sock.sendall(REQ.pack(MAGIC,1,2,*before,*desired)+read(2))
        if parse_response(recv_exact(sock,2*RES.size),2)!=[desired,desired]:
            raise ValueError("write readback mismatch")

def city_request(rows,cols,spacing,base,variation,seed):
    values=(rows,cols,spacing,base,variation,seed)
    ranges=((1,8),(1,8),(100,500),(50,500),(1,500),(0,65535))
    if any(type(v) is not int or not lo<=v<=hi for v,(lo,hi) in zip(values,ranges)):
        raise ValueError("invalid city parameters")
    return REQ.pack(MAGIC,1,3,*values)

def city_layout(raw):
    if len(raw)!=REQ.size: raise ValueError("invalid city frame")
    magic,seq,op,rows,cols,spacing,base,variation,seed=REQ.unpack(raw)
    if (magic,seq,op)!=(MAGIC,1,3) or raw!=city_request(rows,cols,spacing,base,variation,seed):
        raise ValueError("invalid city frame")
    return [(i%cols*spacing,base+(seed+i*73+i//cols*19)%variation,i//cols*spacing,spacing*3//5)
            for i in range(rows*cols)]

def city_response(raw,response):
    layout=city_layout(raw)
    expected=(len(layout),sum(h for _,h,_,_ in layout),max(h for _,h,_,_ in layout))
    if len(response)!=RES.size or RES.unpack(response)!=(MAGIC,1,0,*expected):
        raise ValueError("city response mismatch")
    return expected

# Session requests use the same fixed wire sizes, separate negotiated mode.
# Payload: id/type, three unsigned values, two reserved zeros.
SCENE_CALLS=182
SCENE_OBJECTS=10
# Read the same reviewed catalog in the isolated c4dpy and client interpreters.
import runpy as _runpy
_SCENE_CATALOG=_runpy.run_path(str(Path(__file__).resolve().parents[2]/"capability_registry"/"scene_catalog.py"))
SCENE_MAX=_SCENE_CATALOG["SCENE_LIMIT"]
_SCENE_ROWS={r["opcode"]:r for r in _SCENE_CATALOG["contracts"]()}
_vector_codec=_SCENE_CATALOG["vector_codec"]

def _vector_bounds(row,values):
    field,c=_vector_codec(row)
    return all(c["minimum"]+c["bias"]<=v<=c["maximum"]+c["bias"] for v in values)

def scene_request(seq,op,ident=0,x=0,y=0,z=0,index=0,reserved=0):
    values=(seq,op,ident,x,y,z,index,reserved)
    if any(type(v) is not int or not 0<=v<=0xffffffff for v in values):
        raise ValueError("invalid session frame")
    row=_SCENE_ROWS.get(op)
    if not 1<=seq<=SCENE_MAX or row is None or ident>SCENE_MAX:
        raise ValueError("invalid session operation")
    if reserved or (index and op not in (21,22,23,24)): raise ValueError("reserved scene fields")
    if "native_numeric_read" in row:
        meta=row["native_numeric_read"]
        if y or z or (meta["receiver"]=="object" and (not ident or x)) or (meta["receiver"]=="frame24" and (ident or x>240)):
            raise ValueError("invalid native numeric read")
        if meta["receiver"]=="container":
            p=_SCENE_CATALOG["scalar_parameter"](x)
            if not ident or p is None or p["native_type"]!=meta["parameter_type"]: raise ValueError("invalid stored parameter selector")
    elif "native_scalar_read" in row:
        if bool(ident)!=("object_id" in row["input_types"]) or x or y or z: raise ValueError("invalid native scalar read")
    elif op==4:
        if ident not in _SCENE_CATALOG["ALLOCATABLE_KINDS"].values() or x>SCENE_MAX or y or z: raise ValueError("invalid create")
    elif op in (10,33,34,35,53):
        if ident or x or y or z: raise ValueError("invalid control")
    elif op in (31,32):
        p=_SCENE_CATALOG["scalar_parameter"](x)
        if not ident or x!=1 or p is None or y>240 or (op==31 and not p["minimum"]<=z<=p["maximum"]) or (op==32 and z): raise ValueError("invalid keyframe")
    elif op==36:
        if not ident or not 64<=x<=256 or not 64<=y<=256 or z: raise ValueError("invalid preview")
    elif op==26:
        if ident or max(x,y,z)>1000: raise ValueError("invalid material color")
    elif op in (29,50):
        if not ident or not 1<=x<=SCENE_MAX or y or z: raise ValueError("invalid material reference operation")
    elif op in (30,49):
        if not ident or x or y or z: raise ValueError("invalid material operation")
    elif op==16:
        if not ident or not 1<=x<=SCENE_MAX or y or z: raise ValueError("invalid subtree deletion")
    elif op in (19,20):
        if z or not (3 if op==19 else 2)<=x<=16 or (op==19 and not 1<=y<=x-2) or (op==20 and y): raise ValueError("invalid geometry allocation")
    elif op in (21,22,23,24):
        if not ident or index>=16: raise ValueError("invalid geometry index")
        if op==21 and not _vector_bounds(row,(x,y,z)): raise ValueError("invalid point")
        if op==23 and (max(x,y,z)>=16 or len({x,y,z})!=3): raise ValueError("invalid triangle")
        if op in (22,24) and (x or y or z): raise ValueError("invalid geometry read")
    elif op in (51,52):
        if not ident or x not in {p["selector"] for p in _SCENE_CATALOG["BOOLEAN_PARAMETERS"].values()} or y>1 or z or (op==52 and y): raise ValueError("invalid boolean parameter")
    elif op in (17,18):
        p=_SCENE_CATALOG["scalar_parameter"](x)
        if not ident or p is None or z or (op==17 and not p["minimum"]<=y<=p["maximum"]) or (op==18 and y): raise ValueError("invalid scalar parameter")
    else:
        if not ident: raise ValueError("missing object")
        codec=_vector_codec(row)
        if codec and codec[0] in row["input_types"]:
            if not _vector_bounds(row,(x,y,z)): raise ValueError("invalid vector")
        elif x or y or z: raise ValueError("invalid read")
    return REQ.pack(MAGIC,seq,op,ident,x,y,z,index,reserved)

# Host-to-native signature envelope. The public compatibility frame and its
# response validator remain unchanged until the transport migration is complete.
SIGNATURE_REQ=struct.Struct("<4sI16s4I")
def native_signature_request(raw):
    if len(raw)!=REQ.size:raise ValueError("invalid compatibility frame")
    _,seq,op,ident,x,y,z,index,reserved=REQ.unpack(raw)
    scene_validate(raw,seq)
    row=_SCENE_ROWS[op]
    if row.get("execution_strategy")!="generated_cpp":return raw
    if index or reserved:raise ValueError("unsupported signature envelope fields")
    return SIGNATURE_REQ.pack(b"OB02",seq,bytes.fromhex(row["id"][3:]),ident,x,y,z)

def decode_signature_request(raw):
    if len(raw)!=SIGNATURE_REQ.size:raise ValueError("signature frame size")
    magic,seq,ident,receiver,x,y,z=SIGNATURE_REQ.unpack(raw)
    matches=[r for r in _SCENE_ROWS.values() if r.get("execution_strategy")=="generated_cpp" and r["id"]=="ob:"+ident.hex()]
    if magic!=b"OB02" or len(matches)!=1:raise ValueError("unknown native signature")
    return scene_request(seq,matches[0]["opcode"],receiver,x,y,z)

def scene_validate(raw,seq):
    if len(raw)!=REQ.size: raise ValueError("session frame size")
    magic,n,op,ident,x,y,z,a,b=REQ.unpack(raw)
    if magic!=MAGIC or n!=seq or raw!=scene_request(n,op,ident,x,y,z,a,b):
        raise ValueError("invalid session request")
    return op

def scene_payload_size(raw,header):
    if len(header)!=RES.size: raise ValueError("session response header size")
    _,seq,op,*_=REQ.unpack(raw)
    magic,n,status,x,y,z=RES.unpack(header)
    if magic!=MAGIC or n!=seq or status not in (0,3,4):
        raise ValueError("session failed or uncertain")
    if status:
        if x or y or z: raise ValueError("invalid error response")
        return 0
    numeric=_SCENE_ROWS[op].get("native_numeric_read")
    if numeric is None: return 0
    if (x,y,z)!=(numeric["count"],0,0): raise ValueError("invalid numeric payload header")
    return x*8

def scene_response(raw,response):
    header=response[:RES.size]
    size=scene_payload_size(raw,header)
    if len(response)!=RES.size+size: raise ValueError("session response size")
    _,seq,op,ident,a,b,c,_,_=REQ.unpack(raw)
    magic,n,status,x,y,z=RES.unpack(header)
    if size:
        numeric=_SCENE_ROWS[op]["native_numeric_read"]
        values=struct.unpack("<"+"d"*numeric["count"],response[RES.size:])
        if any(not math.isfinite(v) or not numeric["minimum"]<=v<=numeric["maximum"] for v in values):
            raise ValueError("invalid native numeric result")
        if numeric["receiver"]=="container":
            p=_SCENE_CATALOG["scalar_parameter"](a)
            if p is None or not p["minimum"]-1e-5<=values[0]*p["factor"]<=p["maximum"]+1e-5:
                raise ValueError("invalid stored parameter value")
        if numeric["wire"]=="i32":
            if any(not v.is_integer() for v in values): raise ValueError("nonintegral Int32 result")
            values=tuple(int(v) for v in values)
        return status,values
    if op==10 and (status or y or z or x>SCENE_MAX): raise ValueError("invalid close response")
    if not status:
        row=_SCENE_ROWS[op]
        codec=_vector_codec(row)
        if codec:
            if not _vector_bounds(row,(x,y,z)): raise ValueError("invalid vector response")
            if codec[0] in row["input_types"] and (x,y,z)!=(a,b,c): raise ValueError("vector readback mismatch")
        elif op==4 and (x!=seq or (y,z)!=(ident,a)): raise ValueError("create readback mismatch")
        elif op==9 and (x!=ident or y not in _SCENE_CATALOG["OBJECT_KINDS"].values() or z>SCENE_MAX): raise ValueError("inspect readback mismatch")
        elif op in (31,32):
            p=_SCENE_CATALOG["scalar_parameter"](a)
            if x!=a or y!=b or p is None or not p["minimum"]<=z<=p["maximum"] or (op==31 and z!=c): raise ValueError("keyframe readback mismatch")
        elif op in (33,34,35,53) and (x,y,z)!=(1,0,0): raise ValueError("verified control readback mismatch")
        elif op==36 and (x,y,z)!=(a,b,1): raise ValueError("preview readback mismatch")
        elif op==26 and (x,y,z)!=(seq,0,0): raise ValueError("material creation readback mismatch")
        elif op in (29,50) and (x,y,z)!=(a,0,0): raise ValueError("material reference readback mismatch")
        elif op==30 and (not 1<=x<=SCENE_MAX or y or z): raise ValueError("material assignment readback mismatch")
        elif op in (19,20) and (x,y,z)!=(seq,7 if op==19 else 8,ident): raise ValueError("geometry creation readback mismatch")
        elif op in (23,24) and (max(x,y,z)>=16 or len({x,y,z})!=3 or (op==23 and (x,y,z)!=(a,b,c))): raise ValueError("triangle readback mismatch")
        elif "native_scalar_read" in row:
            scalar=row["native_scalar_read"]
            if not scalar["minimum"]<=x<=scalar["maximum"] or y or z: raise ValueError("native scalar readback mismatch")
        elif op==48:
            kind=next((k for k,v in _SCENE_CATALOG["OBJECT_KINDS"].items() if v==x),None)
            if kind is None or y & ~_SCENE_CATALOG["parameter_mask"](kind) or z & ~y:
                raise ValueError("invalid dynamic parameter discovery result")
        elif "native_resource_read" in row:
            if x>=seq or x==ident or y or z: raise ValueError("invalid resource identity result")
        elif op==16 and (x,y,z)!=(ident,a,0): raise ValueError("subtree deletion readback mismatch")
        elif op==49 and (x,y,z)!=(ident,0,0): raise ValueError("material deletion readback mismatch")
        elif op in (51,52):
            if x!=a or y>1 or z or (op==51 and y!=b): raise ValueError("boolean readback mismatch")
        elif op in (17,18):
            p=_SCENE_CATALOG["scalar_parameter"](a)
            if x!=a or z or p is None or not p["minimum"]<=y<=p["maximum"] or (op==17 and y!=b): raise ValueError("scalar readback mismatch")
    return status,(x,y,z)

def run_exchange(executor,python,*,mcp_info=None,city=False,scene=False,scene_catalog=None,scene_identity=None,preview_bytes=None):
    """Owner calls executor; worker sees only bytes, never host objects."""
    limit=120 if scene else 45 if mcp_info is not None else LIMIT
    if scene and (city or mcp_info is None): raise ValueError("invalid mode")
    batch_count=SCENE_MAX if scene else 1 if city else 2
    pending=queue.Queue(maxsize=1)
    stop=threading.Event()
    report={"verified":False,"auth_rejected":False,"batches":0,"client_pid":None,
            "client_exit_code":None,"client_stage":None,"client_error_type":None,
            "broker_stage":"listen","broker_error_type":None}
    if scene:
        # c4dpy and isolated subprocess entrypoints do not guarantee repo sys.path.
        root=str(Path(__file__).resolve().parents[2])
        if root not in sys.path: sys.path.insert(0,root)
        from host.cinema4d.scene_owner import SceneOwner
        if scene_identity is None:
            if scene_catalog is not None or mcp_info.get("host")!="fixture": raise ValueError("scene identity required")
            scene_identity=("a"*64,"fixture","b"*64)
        owner=SceneOwner(executor,scene_catalog,scene_identity)
        executor=owner.execute
        report["routed_batches"]=0
    token=secrets.token_bytes(32)
    proc=None
    worker=None
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener, tempfile.TemporaryFile() as trace:
        listener.bind(("127.0.0.1",0))
        listener.listen(2)
        listener.settimeout(.2)
        port=listener.getsockname()[1]
        deadline=time.monotonic()+limit
        def accept():
            while not stop.is_set() and time.monotonic()<deadline:
                try: return listener.accept()
                except socket.timeout: continue
            raise TimeoutError("accept stopped")
        def serve():
            try:
                report["broker_stage"]="reject_auth"
                sock,_=accept()
                with sock:
                    sock.settimeout(limit)
                    if hmac.compare_digest(recv_exact(sock,32),token):
                        raise ValueError("expected rejection probe")
                    sock.sendall(b"\0")
                    report["auth_rejected"]=True
                report["broker_stage"]="accept_auth"
                sock,_=accept()
                with sock:
                    sock.settimeout(limit)
                    if not hmac.compare_digest(recv_exact(sock,32),token):
                        sock.sendall(b"\0")
                        return
                    sock.sendall(b"\1")
                    for index in range(batch_count):
                        report["broker_stage"]="read_batch"
                        raw=recv_exact(sock,REQ.size if scene else (index+1)*REQ.size)
                        op=scene_validate(raw,index+1) if scene else None
                        if scene: pass
                        elif city: city_layout(raw)
                        else: validate_batch(raw,index)
                        future=Future()
                        report["broker_stage"]="owner_dispatch"
                        pending.put((raw,future),timeout=limit)
                        response,image=future.result(timeout=limit)
                        if scene: scene_response(raw,response)
                        elif city: city_response(raw,response)
                        else: parse_response(response,index+1)
                        report["broker_stage"]="respond"
                        sock.sendall(response)
                        if image is not None:
                            sock.sendall(struct.pack("<I",len(image))+image)
                        report["batches"]+=1
                        if scene and op==10:
                            report["session_closed"]=True
                            break
                report["broker_stage"]="complete"
            except Exception as exc:
                report["broker_error_type"]=error_type(exc)
        try:
            # Explicitly avoid inheriting account or GitHub credentials.
            env=child_environment(os.environ)
            proc=subprocess.Popen([str(Path(python).resolve(strict=True)),"-I",str(Path(__file__).resolve()),"--client"],
                stdin=subprocess.PIPE,stdout=trace,stderr=subprocess.DEVNULL,env=env)
            report["client_pid"]=proc.pid
            proc.stdin.write(json.dumps({"port":port,"token":token.hex(),"mcp_info":mcp_info,"city":city,"scene":scene,"scene_catalog":scene_catalog}).encode())
            proc.stdin.close()
            worker=threading.Thread(target=serve,daemon=True)
            worker.start()
            while worker.is_alive() and time.monotonic()<deadline:
                if proc.poll() is not None: break
                try: raw,future=pending.get(timeout=.1)
                except queue.Empty: continue
                try:
                    response=executor(raw)
                    if scene: report["routed_batches"]=owner.count
                    image=None
                    if scene and scene_validate(raw,owner.count)==36 and scene_response(raw,response)[0]==0:
                        if preview_bytes is None: raise ValueError("missing preview provider")
                        _,(width,height,_)=scene_response(raw,response)
                        image=preview_bytes()
                        from host.cinema4d.preview import png_bytes_receipt
                        png_bytes_receipt(image,width,height)
                    future.set_result((response,image))
                except Exception: future.set_exception(RuntimeError("owner execution failed"))
            if worker.is_alive() and proc.poll() is None: return report
            stop.set()
            worker.join(timeout=2)
            code=proc.wait(timeout=max(.1,deadline-time.monotonic()))
            report["verified"]=code==0 and not worker.is_alive() and report["auth_rejected"] and ((report.get("session_closed") is True and report["routed_batches"]==report["batches"]) if scene else report["batches"]==batch_count)
            if scene and report["verified"]:
                from capability_registry.scene_evidence import validate
                observed=owner.execution_evidence()
                report["verified"]=validate(observed,scene_identity,SCENE_CALLS,fixture=scene_catalog is None)
                if report["verified"]: report["capability_execution"]=observed
        except Exception as exc:
            report["client_error_type"]=error_type(exc)
        finally:
            stop.set()
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
            if proc is not None: report["client_exit_code"]=proc.returncode
            if worker is not None and worker.is_alive():
                worker.join(timeout=2)
            trace.seek(0)
            details=child_diagnostics(trace.read(8192))
            report.update({k:v for k,v in details.items() if v is not None})
    return report

def run_live(*,mcp=False,city=False,scene=False):
    import c4d
    nonce=os.environ["OMNI_NATIVE_NONCE"]
    if len(nonce)!=32 or any(ch not in "0123456789abcdef" for ch in nonce):
        raise ValueError("invalid challenge")
    plugin_id=int(os.environ["OMNI_PLUGIN_ID"])
    if scene:
        import runpy
        manifest=_SCENE_CATALOG["load_manifest"](os.environ.get("OMNI_SCENE_CATALOG"),os.environ.get("C4D_SDK_ARCHIVE"))
        import hashlib
        binaries=list(Path(os.environ["OMNI_MODULE_PATH"]).rglob("omnibridge_probe*.xdl64"))
        if len(binaries)!=1: raise ValueError("ambiguous module identity")
        with binaries[0].open("rb") as f: binary_hash=hashlib.file_digest(f,"sha256").hexdigest()
        identity=(manifest["sdk_archive_sha256"],str(c4d.GetC4DVersion()),binary_hash)
        # Exercise real concurrent document and checkpoint resumption before
        # the independent full-scene acceptance sequence.
        from host.cinema4d.sessions import verify_managed_sessions
        with tempfile.TemporaryDirectory(prefix="omni-managed-scenes-") as workspace:
            managed=verify_managed_sessions(workspace,manifest,identity,plugin_id)
        executor=runpy.run_path(str(Path(__file__).with_name("persistent_scene.py")))["LiveScene"](nonce,plugin_id)
        from host.cinema4d.preview import read_png, png_bytes_receipt
        def preview_bytes():
            raw=read_png(os.environ["OMNI_PREVIEW_PNG"])
            receipt=executor.preview
            if receipt is None or png_bytes_receipt(raw,receipt["width"],receipt["height"])!=receipt: raise ValueError("preview changed")
            return raw
        report=run_exchange(executor.execute,os.environ["OMNI_RPC_CLIENT_PYTHON"],mcp_info={"host":"Cinema 4D","version":c4d.GetC4DVersion(),"pid":os.getpid()},scene=True,scene_catalog=manifest,scene_identity=identity,preview_bytes=preview_bytes)
        report["managed_sessions"]=managed
        return report
    def execute(raw):
        if city:
            import runpy
            return runpy.run_path(str(Path(__file__).with_name("city_scene.py")))["execute"](raw,nonce,plugin_id)
        # No scene objects cross the thread boundary. This document is disposable.
        doc=c4d.documents.BaseDocument()
        cube=c4d.BaseObject(c4d.Ocube)
        if cube is None: raise RuntimeError("cube allocation failed")
        tag="OmniBridge RPC Challenge "+nonce+" "+raw.hex()
        cube.SetName(tag)
        doc.InsertObject(cube)
        c4d.documents.InsertBaseDocument(doc)
        c4d.CallCommand(plugin_id)
        name=cube.GetName()
        prefix="OmniBridge RPC Response "+nonce+" "
        if not name.startswith(prefix) or len(name)!=len(prefix)+2*(len(raw)//REQ.size)*RES.size:
            raise RuntimeError("missing native response")
        return bytes.fromhex(name[len(prefix):])
    info={"host":"Cinema 4D","version":c4d.GetC4DVersion(),"pid":os.getpid()} if mcp else None
    return run_exchange(execute,os.environ["OMNI_RPC_CLIENT_PYTHON"],mcp_info=info,city=city)

if __name__=="__main__" and sys.argv[1:]==["--client"]:
    try:
        print("OMNI_STAGE configuration",flush=True)
        raw=sys.stdin.buffer.read(262145)
        if len(raw)>262144: raise ValueError("client configuration too large")
        config=json.loads(raw)
        if config.get("mcp_info") is not None:
            import runpy
            runpy.run_path(str(Path(__file__).with_name("mcp_lab.py")))["run_client"](config)
        else:
            print("OMNI_STAGE raw_client",flush=True)
            client(config["port"],bytes.fromhex(config["token"]))
        print("OMNI_STAGE complete",flush=True)
    except Exception as exc:
        print("OMNI_ERROR "+error_type(exc),flush=True)
        raise SystemExit(1)
