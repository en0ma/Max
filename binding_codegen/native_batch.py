"""Compile discovered SDK signatures in deterministic, isolated batches.

No candidate is linked into the plugin or granted runtime authority here.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from capability_registry.registry import key_for,signature
from auto_discovery.synthesize import HEADER,discover as discover_zero,generate as generate_zero
from parameter_synthesis.synthesize import discover as discover_args,schema,generate as generate_args
from binding_codegen.factory_candidates import discover as discover_factories,schema as factory_schema,generate as generate_factory
from binding_codegen.borrowed_candidates import discover as discover_borrowed,schema as borrowed_schema,generate as generate_borrowed

def plan(archive):
    rows={}
    zero,zamb=discover_zero(archive)
    args,aamb=discover_args(archive)
    factories,famb=discover_factories(archive)
    borrowed,bamb=discover_borrowed(archive)
    schemas={"args":schema,"factory":factory_schema,"borrowed":borrowed_schema}
    for family,items in (("zero",zero),("args",args),("factory",factories),("borrowed",borrowed)):
        for source in items:
            sig=(signature(source["class"],source["method"],source["return"],()) if family=="zero"
                 else schemas[family](source)["native_signature"])
            ident=key_for(sig)
            if ident in rows:raise ValueError("duplicate signature")
            rows[ident]={"id":ident,"signature":sig,"family":family,"source":source}
    return [rows[k] for k in sorted(rows)],{"zero":zamb,"parameterized":aamb,"factory":famb,"borrowed":bamb}

def render_batch(rows):
    if not rows or len({r["id"] for r in rows})!=len(rows):raise ValueError("invalid batch")
    output=[HEADER]
    if any(r["family"]=="factory" for r in rows):output.append('#include "omni_owned_resource.h"\n')
    if any(r["family"]=="borrowed" for r in rows):output.append('#include "omni_native_call.h"\n')
    for row in rows:
        src=row["source"]
        if row["family"]=="zero":
            sig=signature(src["class"],src["method"],src["return"],())
            code=generate_zero(src);symbol="ob_auto_"+src["class"]+"_"+src["method"]
        elif row["family"]=="args":
            desc=schema(src);sig=desc["native_signature"];code=generate_args(src);symbol=desc["id"]
        elif row["family"]=="factory":
            sig=factory_schema(src)["native_signature"];code=generate_factory(src);symbol="ob_batch_"+row["id"][3:]
        elif row["family"]=="borrowed":
            sig=borrowed_schema(src)["native_signature"];code=generate_borrowed(src);symbol="ob_batch_"+row["id"][3:]
        else:raise ValueError("invalid family")
        if row["signature"]!=sig or row["id"]!=key_for(sig) or not code.startswith(HEADER):
            raise ValueError("signature mismatch")
        token=row["id"].split(":")[1]
        body=code[len(HEADER):].replace('extern "C" int '+symbol+'(', 'extern "C" int ob_batch_'+token+'(')
        if "int ob_batch_"+token+"(" not in body:raise ValueError("symbol mismatch")
        output.extend(["namespace ob_batch_"+token+" {\n",body,"}\n"])
    return "".join(output)

def compile_plan(rows,compiler,*,batch_size=16,max_attempts=128):
    if type(batch_size) is not int or not 1<=batch_size<=64 or type(max_attempts) is not int or not 1<=max_attempts<=4096:
        raise ValueError("invalid compile budget")
    if len({r["id"] for r in rows})!=len(rows):raise ValueError("duplicate plan")
    results={};attempts=0
    def visit(group):
        nonlocal attempts
        if attempts>=max_attempts:
            for row in group:results[row["id"]]="deferred_budget"
            return
        attempts+=1
        ok,reason=compiler(render_batch(group),attempts)
        if type(ok) is not bool or not isinstance(reason,str) or (not ok and reason=="object_compiled"):
            raise ValueError("invalid compiler receipt")
        if ok:
            for row in group:results[row["id"]]="object_compiled"
        elif len(group)==1:results[group[0]["id"]]=reason
        else:
            mid=len(group)//2
            visit(group[:mid]);visit(group[mid:])
    for i in range(0,len(rows),batch_size):visit(rows[i:i+batch_size])
    return [{"id":r["id"],"signature":r["signature"],"status":results[r["id"]]} for r in rows],attempts

def select_window(rows,window,required):
    if len(required)!=len(set(required)):raise ValueError("duplicate required signature")
    available={r["signature"]:r for r in rows}
    if any(s not in available for s in required):raise ValueError("required signature not discovered")
    selected={r["id"]:r for r in window}
    for s in required:selected[available[s]["id"]]=available[s]
    if not 1<=len(selected)<=4096:raise ValueError("invalid candidate window")
    return [selected[k] for k in sorted(selected)]

def main():
    p=argparse.ArgumentParser()
    for name in ("archive","build","project","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--include-signature",action="append",default=[],help="Explicit reviewed signature required in this compile window")
    p.add_argument("--offset",type=int,default=0)
    p.add_argument("--limit",type=int,default=32)
    p.add_argument("--batch-size",type=int,default=8)
    p.add_argument("--max-attempts",type=int,default=64)
    a=p.parse_args()
    if a.offset<0 or not 1<=a.limit<=4096:raise ValueError("invalid candidate window")
    a.out.mkdir(parents=True,exist_ok=True)
    from sdk_compiler.msvc_verify import trace_command,windows_args,reusable_flags,classify
    with a.archive.open("rb") as source:archive_hash=hashlib.file_digest(source,"sha256").hexdigest()
    rows,exclusions=plan(a.archive);window=rows[a.offset:a.offset+a.limit]
    selected=select_window(rows,window,a.include_signature)
    _,command=trace_command(a.build);flags=reusable_flags(windows_args(command))
    if not any(x.upper().startswith("/I") for x in flags):raise RuntimeError("missing compiler include flags")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        def compiler(code,attempt):
            source=root/(str(attempt)+".cpp");obj=source.with_suffix(".obj")
            native_include=Path(__file__).resolve().parents[1]/"native/cinema4d/module_template/source"
            source.write_text(code,encoding="utf-8")
            proc=subprocess.run(["cl.exe",*flags,"/I"+str(native_include),"/c",str(source),"/Fo"+str(obj)],
                cwd=a.project.resolve().parent,capture_output=True,text=True,errors="replace",timeout=120)
            ok=proc.returncode==0 and obj.is_file()
            return ok,"object_compiled" if ok else classify(proc.stdout+"\n"+proc.stderr)
        results,attempts=compile_plan(selected,compiler,batch_size=a.batch_size,max_attempts=a.max_attempts)
    counts=dict(Counter(r["status"] for r in results))
    report={"evidence":"real_sdk_batch_object_compilation","archive_sha256":archive_hash,"discovered":len(rows),
        "offset":a.offset,"selected":len(selected),"next_offset":a.offset+len(window),
        "compiler_processes":attempts,"counts":counts,"exclusions":exclusions,"linked":False,"runtime_enabled":False}
    (a.out/"batch-evidence.private.json").write_text(json.dumps({"report":report,"results":results},indent=2),encoding="utf-8")
    (a.out/"batch-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    required=set(a.include_signature)
    if not counts.get("object_compiled") or any(r["signature"] in required and r["status"]!="object_compiled" for r in results):raise SystemExit(1)
if __name__=="__main__":main()
