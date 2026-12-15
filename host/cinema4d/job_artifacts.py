"""Trusted job preview artifacts, addressed only by published result IDs."""
import base64
import re
from host.cinema4d.preview import MAX_PNG_BYTES,png_bytes_receipt,read_png

RENDER_DIR=re.compile(r"render-[a-f0-9]{32}")
FRAME_FILE=re.compile(r"-?[0-9]{1,6}\.png")
MAX_RENDER_DIRS=1024
MAX_RENDER_BYTES=512*1024*1024

def usage(root):
    count=total=0
    for directory in root.iterdir():
        if not RENDER_DIR.fullmatch(directory.name):continue
        if directory.is_symlink() or not directory.is_dir():raise ValueError("invalid render artifact directory")
        count+=1
        for path in directory.iterdir():
            if path.is_symlink() or not path.is_file() or not FRAME_FILE.fullmatch(path.name):
                raise ValueError("invalid render artifact file")
            total+=path.stat().st_size
    return count,total

def preflight(root,args):
    frames=args["last"]-args["first"]+1
    if type(frames) is not int or not 1<=frames<=8:raise ValueError("render frame limit")
    count,total=usage(root)
    if count>=MAX_RENDER_DIRS or total+frames*MAX_PNG_BYTES>MAX_RENDER_BYTES:
        raise ValueError("job render artifact quota")

def verified_frame(root,result,frame):
    if (type(result) is not dict or set(result)!={"render_id","frames"} or
        type(result["render_id"]) is not str or not RENDER_DIR.fullmatch("render-"+result["render_id"]) or
        type(frame) is not int or not -100000<=frame<=100000):
        raise ValueError("invalid render receipt")
    matches=[row for row in result["frames"] if row["frame"]==frame]
    if len(matches)!=1:raise ValueError("unknown preview frame")
    row=matches[0]
    if set(row)!={"frame","width","height","bytes","sha256"}:raise ValueError("invalid preview receipt")
    directory=root/("render-"+result["render_id"]);path=directory/(str(frame)+".png")
    if directory.is_symlink() or not directory.is_dir() or path.is_symlink() or not path.is_file():
        raise ValueError("preview artifact unavailable")
    raw=read_png(path)
    actual=png_bytes_receipt(raw,row["width"],row["height"])
    if actual!={key:value for key,value in row.items() if key!="frame"}:
        raise ValueError("preview artifact changed")
    return row,raw

def verify_result(root,args,result):
    if type(result) is not dict or type(result.get("frames")) is not list or [r["frame"] for r in result["frames"]]!=list(range(args["first"],args["last"]+1)):
        raise ValueError("render frame receipt mismatch")
    for row in result["frames"]:
        if (row["width"],row["height"])!=(args["width"],args["height"]):raise ValueError("render dimensions mismatch")
        verified_frame(root,result,row["frame"])
    count,total=usage(root)
    if count>MAX_RENDER_DIRS or total>MAX_RENDER_BYTES:raise ValueError("job render artifact quota")

def published_preview(service,job_id,result_id,frame):
    data=service.load(job_id)
    if type(result_id) is not str or result_id not in data["results"]:raise ValueError("unknown published preview")
    # Results are tied to the immutable plan, not arbitrary caller receipts.
    calls=[call for stage in data["stages"][:data["cursor"]] for call in stage if call["id"]==result_id]
    if len(calls)!=1 or service.rows[calls[0]["capability_id"]]["name"]!="render_frames":
        raise ValueError("published render result required")
    receipt,raw=verified_frame(service.checkpoints.root,data["results"][result_id],frame)
    return {"job_id":job_id,"result_id":result_id,"receipt":receipt,"mime_type":"image/png",
            "image_base64":base64.b64encode(raw).decode("ascii")}
