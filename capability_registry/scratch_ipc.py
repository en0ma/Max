"""R007.1 private subprocess fixture protocol.

Only runs a trusted locally compiled fixture executable. No remote endpoints.
A whole batch is sent once; timeout or protocol failure is not retried.
"""
import struct
import subprocess
from pathlib import Path

REQUEST=struct.Struct("<4sII6I")
RESPONSE=struct.Struct("<4sII3I")
MAGIC=b"OB01"
STATUS={0:"ok",1:"malformed",2:"sequence",3:"invalid",4:"stale",5:"restored",
        6:"uncertain",7:"quarantined",8:"wrong_thread"}

def _dims(v):
    if len(v)!=3 or any(type(x) is not int or not 1<=x<=10000 for x in v):
        raise ValueError("invalid dimensions")
    return tuple(v)
def read(seq):
    return REQUEST.pack(MAGIC,seq,1,0,0,0,0,0,0)
def write(seq,expected,desired):
    return REQUEST.pack(MAGIC,seq,2,*_dims(expected),*_dims(desired))
def exchange(executable,frames,timeout=5):
    """Single disposable subprocess; returns no results on transport failure."""
    path=Path(executable).resolve(strict=True)
    frames=list(frames)
    if not 1<=len(frames)<=1024 or any(type(f) is not bytes or len(f)!=REQUEST.size for f in frames):
        raise ValueError("invalid frame batch")
    result=subprocess.run([str(path)],input=b"".join(frames),capture_output=True,
                          timeout=timeout,check=True)
    if len(result.stdout)!=len(frames)*RESPONSE.size:
        raise RuntimeError("response length mismatch")
    responses=[]
    for frame,response in zip(frames,RESPONSE.iter_unpack(result.stdout)):
        magic,seq,status,*dims=response
        _,expected_seq,*_=REQUEST.unpack(frame)
        if magic!=MAGIC or seq!=expected_seq or status not in STATUS:
            raise RuntimeError("invalid response")
        if status==0: _dims(dims)
        elif any(dims): raise RuntimeError("unexpected error payload")
        responses.append({"sequence":seq,"status":STATUS[status],"dimensions":tuple(dims)})
    return responses
