"""One-shot authenticated localhost RPC lab. Not a production network service."""
import hmac
import json
import os
from pathlib import Path
import queue
import secrets
import socket
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import Future

REQ=struct.Struct("<4sII6I")
RES=struct.Struct("<4sII3I")
MAGIC=b"OB01"
LIMIT=12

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

def run_exchange(executor,python,*,mcp_info=None):
    """Owner calls executor; worker sees only bytes, never host objects."""
    limit=45 if mcp_info is not None else LIMIT
    pending=queue.Queue(maxsize=1)
    report={"verified":False,"auth_rejected":False,"batches":0,"client_pid":None}
    token=secrets.token_bytes(32)
    proc=None
    worker=None
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0))
        listener.listen(2)
        listener.settimeout(limit)
        port=listener.getsockname()[1]
        def serve():
            try:
                sock,_=listener.accept()
                with sock:
                    sock.settimeout(limit)
                    if hmac.compare_digest(recv_exact(sock,32),token):
                        raise ValueError("expected rejection probe")
                    sock.sendall(b"\0")
                    report["auth_rejected"]=True
                sock,_=listener.accept()
                with sock:
                    sock.settimeout(limit)
                    if not hmac.compare_digest(recv_exact(sock,32),token):
                        sock.sendall(b"\0")
                        return
                    sock.sendall(b"\1")
                    for index in range(2):
                        raw=recv_exact(sock,(index+1)*REQ.size)
                        validate_batch(raw,index)
                        future=Future()
                        pending.put((raw,future),timeout=limit)
                        response=future.result(timeout=limit)
                        parse_response(response,index+1)
                        sock.sendall(response)
                        report["batches"]+=1
            except Exception:
                return
        try:
            # Explicitly avoid inheriting account or GitHub credentials.
            env={k:v for k,v in os.environ.items() if k.upper() in
                 {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","SYSTEMDRIVE","HOME","USERPROFILE","LD_LIBRARY_PATH"}}
            proc=subprocess.Popen([str(Path(python).resolve(strict=True)),"-I",str(Path(__file__).resolve()),"--client"],
                stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
            report["client_pid"]=proc.pid
            proc.stdin.write(json.dumps({"port":port,"token":token.hex(),"mcp_info":mcp_info}).encode())
            proc.stdin.close()
            worker=threading.Thread(target=serve,daemon=True)
            worker.start()
            deadline=time.monotonic()+limit
            while worker.is_alive() and time.monotonic()<deadline:
                try: raw,future=pending.get(timeout=.1)
                except queue.Empty: continue
                try: future.set_result(executor(raw))
                except Exception: future.set_exception(RuntimeError("owner execution failed"))
            if worker.is_alive(): return report
            worker.join()
            code=proc.wait(timeout=max(.1,deadline-time.monotonic()))
            report["verified"]=code==0 and report["auth_rejected"] and report["batches"]==2
        except Exception:
            pass
        finally:
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
            if worker is not None and worker.is_alive():
                listener.close()
                worker.join(timeout=limit+1)
    return report

def run_live(*,mcp=False):
    import c4d
    nonce=os.environ["OMNI_NATIVE_NONCE"]
    if len(nonce)!=32 or any(ch not in "0123456789abcdef" for ch in nonce):
        raise ValueError("invalid challenge")
    plugin_id=int(os.environ["OMNI_PLUGIN_ID"])
    def execute(raw):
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
    return run_exchange(execute,os.environ["OMNI_RPC_CLIENT_PYTHON"],mcp_info=info)

if __name__=="__main__" and sys.argv[1:]==["--client"]:
    config=json.loads(sys.stdin.buffer.read(1024))
    if config.get("mcp_info") is not None:
        import runpy
        runpy.run_path(str(Path(__file__).with_name("mcp_lab.py")))["run_client"](config)
    else:
        client(config["port"],bytes.fromhex(config["token"]))
