"""Bounded preview artifact checks shared by the host and independent runner."""
import hashlib
from pathlib import Path
import struct
import tempfile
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

def render_latest(doc,camera,path,width,height,previous=None):
    """Publish only a fresh verified render; keep the previous artifact on failure."""
    target=Path(path)
    if previous is None:
        if target.exists(): raise ValueError("unexpected existing preview")
    elif png_receipt(target,previous["width"],previous["height"])!=previous:
        raise ValueError("previous preview changed")
    with tempfile.TemporaryDirectory(prefix="omni-preview-",dir=target.parent) as directory:
        staged=Path(directory)/"preview.png"
        receipt=render(doc,camera,staged,width,height)
        if png_receipt(staged,width,height)!=receipt: raise ValueError("staged preview changed")
        staged.replace(target)
    return receipt

def render(doc,camera,path,width,height):
    import c4d
    target=Path(path)
    if target.exists(): raise ValueError("preview already exists")
    draw=doc.GetRenderBaseDraw()
    if draw is None or camera.GetType()!=c4d.Ocamera: raise RuntimeError("camera unavailable")
    prior=draw.GetSceneCamera(doc)
    settings=doc.GetActiveRenderData().GetDataInstance().GetClone(c4d.COPYFLAGS_NONE)
    settings[c4d.RDATA_RENDERENGINE]=c4d.RDATA_RENDERENGINE_STANDARD
    settings[c4d.RDATA_XRES]=float(width)
    settings[c4d.RDATA_YRES]=float(height)
    settings[c4d.RDATA_FRAMESEQUENCE]=c4d.RDATA_FRAMESEQUENCE_CURRENTFRAME
    settings[c4d.RDATA_SAVEIMAGE]=False
    settings[c4d.RDATA_MULTIPASS_ENABLE]=False
    bitmap=c4d.bitmaps.BaseBitmap()
    if bitmap.Init(width,height,24)!=c4d.IMAGERESULT_OK: raise RuntimeError("bitmap allocation")
    draw.SetSceneCamera(camera)
    try:
        if c4d.documents.RenderDocument(doc,settings,bitmap,c4d.RENDERFLAGS_EXTERNAL)!=c4d.RENDERRESULT_OK: raise RuntimeError("render failed")
        if bitmap.Save(str(target),c4d.FILTER_PNG)!=c4d.IMAGERESULT_OK: raise RuntimeError("preview save failed")
    finally:
        draw.SetSceneCamera(prior)
    result=png_receipt(target,width,height)
    decoded=c4d.bitmaps.BaseBitmap()
    code,_=decoded.InitWith(str(target))
    if code!=c4d.IMAGERESULT_OK or (decoded.GetBw(),decoded.GetBh())!=(width,height): raise RuntimeError("preview decode failed")
    colors={decoded.GetPixel(x,y) for x in range(width) for y in range(height)}
    if len(colors)<2: raise RuntimeError("uniform preview")
    return result
