"""Compiler-driven wrapper verification using the actual MSVC build context.

Generate only reviewed zero-argument const scalar getters. An SDK syntax hit is
a proposal, not proof that a method belongs to the class. MSVC verifies each
proposal independently; no generated method is executed. Clang AST remains
a separate semantic discovery route.
"""
import argparse
import collections
import ctypes
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

REVIEWED = {
    "BaseTime": ("Get", "GetNumerator", "GetDenominator"),
    "PointObject": ("GetPointCount",),
    "PolygonObject": ("GetPolygonCount",),
    "BaseDocument": ("GetFps", "GetBaseDrawCount"),
    "BaseObject": ("GetType",),
}
def proposals(records):
    hits=set()
    for record in records:
        if not any(part=="cinema.framework" for part in record["header"].split("/")):
            continue
        for symbol in record["symbols"]:
            if symbol["kind"] not in ("function_declarator","function_definition"):
                continue
            label=symbol["label"]
            for cls, methods in REVIEWED.items():
                for method in methods:
                    if re.search(r"\b"+re.escape(method)+r"\s*\(",label):
                        hits.add((cls,method))
    return sorted(hits)

def generate(cls,method):
    if method not in REVIEWED.get(cls,()):
        raise ValueError("unreviewed candidate")
    # Require an actual unambiguous const nonstatic member signature.
    return f'''#include "c4d.h"
#include <type_traits>
using Obj = cinema::{cls};
using Ret = decltype(static_cast<const Obj&>(*static_cast<const Obj*>(nullptr)).{method}());
static_assert(std::is_same_v<Ret, bool> || std::is_same_v<Ret, int> ||
              std::is_same_v<Ret, long long> || std::is_same_v<Ret, float> ||
              std::is_same_v<Ret, double>, "unsupported return");
using Signature = Ret (Obj::*)() const;
constexpr Signature native_method = static_cast<Signature>(&Obj::{method});
extern "C" Ret omni_{cls}_{method}(const Obj* obj) {{
    return (obj->*native_method)();
}}
'''
def windows_args(line):
    from ctypes import wintypes
    count=ctypes.c_int()
    shell=ctypes.windll.shell32
    shell.CommandLineToArgvW.argtypes=[wintypes.LPCWSTR,ctypes.POINTER(ctypes.c_int)]
    shell.CommandLineToArgvW.restype=ctypes.POINTER(wintypes.LPWSTR)
    result=shell.CommandLineToArgvW("placeholder "+line,ctypes.byref(count))
    if not result:
        raise OSError("Windows command-line parsing failed")
    try:
        return [result[i] for i in range(1,count.value)]
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes=[wintypes.HLOCAL]
        ctypes.windll.kernel32.LocalFree.restype=wintypes.HLOCAL
        ctypes.windll.kernel32.LocalFree(result)

def trace_command(build):
    matches=[]
    for path in build.rglob("CL.command.1.tlog"):
        if "omnibridge_probe" not in str(path).lower():
            continue
        raw=path.read_bytes()
        lines=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig",errors="replace").splitlines()
        for i,line in enumerate(lines[:-1]):
            if line.startswith("^") and re.search(r"[/\\]main\.cpp(?:\||$)",line,re.I):
                matches.append((path,lines[i+1]))
    if len(matches)!=1:
        raise RuntimeError("Expected one successful plugin main.cpp compiler trace, found "+str(len(matches)))
    return matches[0]

def reusable_flags(args):
    out=[]
    skip_next=False
    for arg in args:
        if skip_next:
            skip_next=False
            continue
        lower=arg.lower()
        if lower.endswith((".cpp",".cxx",".cc")) and not arg.startswith(("/","-")):
            continue
        if lower in ("/c","/mp","/fs","/zi","/z7","/showincludes"):
            continue
        # MSVC output/PCH paths must not overwrite baseline build artifacts.
        if any(lower.startswith(x) for x in ("/fo","/fd","/fp","/yu","/yc","/fa","/fr","/fe","/mp")):
            if lower in ("/fo","/fd","/fp","/yu","/yc","/fa","/fr","/fe"):
                skip_next=True
            continue
        if lower.startswith(("/tp","/tc")) and lower not in ("/tp","/tc"):
            continue
        if arg.startswith("@"):
            raise RuntimeError("Unexpected nested response file in compiler trace")
        out.append(arg)
    return out

def classify(stderr):
    if re.search(r"fatal error C1083|file not found",stderr,re.I):
        return "missing_header"
    if re.search(r"C2039|no member named",stderr,re.I):
        return "missing_member"
    if re.search(r"C2338|static assertion",stderr,re.I):
        return "type_or_contract_rejected"
    if re.search(r"C2440|C2446|C266|cannot convert",stderr,re.I):
        return "signature_mismatch"
    return "other_compiler_error"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--index",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cl",default="cl.exe")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    report={"evidence":"real_sdk_msvc_object_verification","runtime_tested":False,
            "link_verified":False,"status":"started","proposals":0,"compiled":0,"rejected":{}}
    def save():
        (a.out/"msvc-wrapper-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    try:
        _,command=trace_command(a.build)
        args=reusable_flags(windows_args(command))
        if not any(x.upper().startswith("/I") for x in args):
            raise RuntimeError("No include flags from successful compiler trace")
        candidates=proposals(json.loads(a.index.read_text(encoding="utf-8")))
        report["proposals"]=len(candidates)
        rejected=collections.Counter()
        details=[]
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp)
            for cls,method in candidates:
                name=cls+"_"+method
                source=temp/(name+".cpp")
                obj=temp/(name+".obj")
                source.write_text(generate(cls,method),encoding="utf-8")
                proc=subprocess.run([a.cl,*args,"/c",str(source),"/Fo"+str(obj)],
                       cwd=a.project.resolve().parent,capture_output=True,text=True,errors="replace",timeout=120)
                ok=proc.returncode==0 and obj.is_file()
                reason="compiled" if ok else classify(proc.stdout+"\n"+proc.stderr)
                if ok:
                    report["compiled"]+=1
                else:
                    rejected[reason]+=1
                details.append({"class":cls,"method":method,"status":reason,
                                "diagnostic":(proc.stdout+"\n"+proc.stderr)[-6000:] if not ok else ""})
        report["rejected"]=dict(rejected)
        (a.out/"msvc-wrapper-details.private.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
        report["status"]="compiled_object_only" if report["compiled"] else "no_candidates_compiled"
    except Exception as exc:
        report["status"]="infrastructure_failure"
        report["failure"]=str(exc)
        raise
    finally:
        save()
        print(json.dumps(report,indent=2))
    if not report["compiled"]:
        raise SystemExit(1)
if __name__=="__main__":
    main()
