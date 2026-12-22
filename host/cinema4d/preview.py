"""Bounded preview artifact checks shared by the host and independent runner."""
import hashlib
from pathlib import Path
import struct
import zlib

MAX_PNG_BYTES=1048576

def read_png(path):
    with Path(path).open("rb") as f:
        return f.read(MAX_PNG_BYTES+1)

def png_receipt(path,width,height):
    return png_bytes_receipt(read_png(path),width,height)

def png_bytes_receipt(raw,width,height):
    if type(raw) is not bytes or not (64<=width<=256 and 64<=height<=256): raise ValueError("preview bounds")
    if len(raw)>MAX_PNG_BYTES or raw[:8]!=b"\x89PNG\r\n\x1a\n": raise ValueError("invalid PNG")
    cursor=8
    chunks=[]
    while cursor+12<=len(raw):
        size=struct.unpack_from(">I",raw,cursor)[0]
        end=cursor+12+size
        if end>len(raw): raise ValueError("truncated PNG")
        tag=raw[cursor+4:cursor+8]; data=raw[cursor+8:end-4]
        if zlib.crc32(tag+data)&0xffffffff!=struct.unpack_from(">I",raw,end-4)[0]: raise ValueError("PNG CRC")
        if not chunks:
            if tag!=b"IHDR" or size!=13 or struct.unpack_from(">II",data)!=(width,height): raise ValueError("preview dimensions")
        elif tag==b"IHDR": raise ValueError("duplicate PNG header")
        chunks.append(tag)
        cursor=end
        if tag==b"IEND":
            if size or cursor!=len(raw): raise ValueError("invalid PNG ending")
            break
    if not chunks or chunks[-1]!=b"IEND" or b"IDAT" not in chunks: raise ValueError("incomplete PNG")
    return {"width":width,"height":height,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

