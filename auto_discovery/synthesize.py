"""Automatic Cinema SDK candidate synthesis (compile-only).

No class or method allowlist is used; supported grammar and a trial budget bound compilation.
Unpreprocessed syntax is a hypothesis; C++ compilation validates type and
signature, not semantics. Never link or expose these unreviewed candidates.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

# Core receivers get first trials, but this is not an allowlist.
CORE_PRIORITY = ("BaseTime","PointObject","PolygonObject","BaseDocument","BaseObject",
                 "BaseDraw","BaseList2D","BaseContainer","GeData","BaseMaterial")
def class_priority(name):
    return (CORE_PRIORITY.index(name) if name in CORE_PRIORITY else len(CORE_PRIORITY),name)
# Native name -> (transport element type, component expressions).
TYPES = {
    "Bool": ("std::uint8_t", ("value",)),
    "bool": ("std::uint8_t", ("value",)),
    "Int32": ("std::int32_t", ("value",)),
    "Int64": ("std::int64_t", ("value",)),
    "UInt32": ("std::uint32_t", ("value",)),
    "UInt64": ("std::uint64_t", ("value",)),
    "Float": ("double", ("value",)),
    "Float64": ("double", ("value",)),
    "Float32": ("float", ("value",)),
    "Vector": ("double", tuple("value."+x for x in "xyz")),
    "Matrix": ("double", tuple("value."+v+"."+x for v in ("off","sqmat.v1","sqmat.v2","sqmat.v3") for x in "xyz")),
}
# Const references are copied immediately; no pointer or reference is exported.
for _type in tuple(TYPES):
    TYPES["const "+_type+"&"]=TYPES[_type]

def native_type(t):
    if t in ("bool","const bool&"): return t
    if t.startswith("const "): return "const cinema::"+t[6:]
    return "cinema::"+t

def result_declarator(raw,child):
    typ=child.child_by_field_name("type")
    decl=child.child_by_field_name("declarator")
    if typ is None or decl is None: return None,None
    ret=spelling(raw,typ).strip().removeprefix("cinema::")
    qualifiers=[spelling(raw,x).strip() for x in child.named_children if x.type=="type_qualifier"]
    if decl.type=="reference_declarator":
        nested=next((x for x in decl.named_children if x.type=="function_declarator"),None)
        if qualifiers!=["const"] or nested is None or not spelling(raw,decl).strip().startswith("&") or spelling(raw,decl).strip().startswith("&&"):
            return None,None
        ret="const "+ret+"&"
        decl=nested
    elif qualifiers: return None,None
    return (ret,decl) if decl.type=="function_declarator" and ret in TYPES else (None,None)
NAME = re.compile(r"^(?:Get|Is|Has)[A-Za-z0-9_]+$")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z_0-9]*$")
HEADER = '#include "c4d.h"\n#include <cstdint>\n#include <type_traits>\n#include <utility>\n'
def spelling(source,node):
    return source[node.start_byte:node.end_byte].decode("utf-8","replace")
def candidate_class(raw,node,name):
    # The emitter targets cinema::Name. Skip nested classes and explicit
    # foreign namespaces; macro-defined scopes remain compiler hypotheses.
    if not IDENT.fullmatch(name): return False
    parent=node.parent
    while parent is not None:
        if parent.type in ("class_specifier","struct_specifier","union_specifier"): return False
        if parent.type=="namespace_definition":
            ns=parent.child_by_field_name("name")
            if ns is None or spelling(raw,ns)!="cinema": return False
        parent=parent.parent
    return True

# Maxon's SDK uses compiler-specific inheritance annotation macros between
# class/struct and the identifier. Strip only this known declaration token
# for syntax analysis, preserving byte offsets, line provenance and names.
# The original SDK header and exact C++ member-pointer trial are unchanged.
CLASS_ANNOTATION=re.compile(rb"\b(?:class|struct)[ \t]+(CINEWARE_(?:SINGLE|MULTIPLE|VIRTUAL)INHERITANCE)(?=[ \t]+[A-Za-z_])")
def declaration_source(raw):
    clean=bytearray(raw)
    for match in CLASS_ANNOTATION.finditer(raw):
        start,end=match.span(1)
        clean[start:end]=b" "*(end-start)
    return bytes(clean)

def conditional_access_unknown(node):
    pending=list(node.named_children)
    while pending:
        child=pending.pop()
        if child.type=="access_specifier":return True
        if child.type not in ("class_specifier","struct_specifier","union_specifier","function_definition"):
            pending.extend(child.named_children)
    return False

def class_records(source,root,header):
    """Extract only direct, error-free members with visible access labels."""
    stack=[root]
    while stack:
        node=stack.pop()
        stack.extend(reversed(node.named_children))
        if node.type not in ("class_specifier","struct_specifier"):
            continue
        name=node.child_by_field_name("name")
        body=node.child_by_field_name("body")
        if not name or not body:
            continue
        cls=spelling(source,name)
        if not candidate_class(source,node,cls):
            continue
        access="private" if node.type=="class_specifier" else "public"
        # A conditional access label cannot be interpreted without preprocessing.
        for child in body.named_children:
            if child.type=="access_specifier":
                access=spelling(source,child).strip().rstrip(":")
                continue
            if child.type.startswith("preproc_"):
                if conditional_access_unknown(child):access="unknown"
                continue
            if child.type not in ("field_declaration","declaration","function_definition"):
                continue
            if access!="public" or child.has_error:
                continue
            ret,decl=result_declarator(source,child)
            if decl is None: continue
            method=decl.child_by_field_name("declarator")
            params=decl.child_by_field_name("parameters")
            if not method or not params or method.type not in ("identifier","field_identifier"):
                continue
            name=spelling(source,method)
            if not NAME.fullmatch(name):
                continue
            # Strictly zero parameters, const, no ref qualifier, no static,
            # no attributes or trailing return, and no extra declarators.
            if spelling(source,params).strip()!="()":
                continue
            tail=source[params.end_byte:decl.end_byte].decode("utf-8","replace").strip()
            if tail not in ("const","const noexcept"):
                continue
            if any(x.type in ("storage_class_specifier","attribute_declaration",
                              "attribute_specifier","explicit_function_specifier") for x in child.named_children):
                continue
            if ret not in TYPES:
                continue
            yield {"class":cls,"method":name,"return":ret,"header":header,
                   "line":child.start_point.row+1,"noexcept":tail.endswith("noexcept")}
def discover(archive):
    from tree_sitter import Language,Parser
    import tree_sitter_cpp
    parser=Parser(Language(tree_sitter_cpp.language()))
    found=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            if "cinema.framework" not in path.parts or path.suffix.lower() not in (".h",".hpp",".hxx",".inl"):
                continue
            raw=declaration_source(z.read(name))
            for row in class_records(raw,parser.parse(raw).root_node,name):
                found[(row["class"],row["method"])].append(row)
    # Ambiguous declarations (including preprocessor alternatives) are excluded.
    rows=[v[0] for _,v in sorted(found.items()) if len(v)==1]
    return rows,sum(len(v)>1 for v in found.values())
def generate(row):
    cls,method,ret=(row[k] for k in ("class","method","return"))
    if not IDENT.fullmatch(cls) or not NAME.fullmatch(method) or ret not in TYPES:
        raise ValueError("candidate outside supported grammar")
    ctype,fields=TYPES[ret]
    native=native_type(ret)
    value_type="Ret" if ret.endswith("&") else "const Ret"
    writes="\n".join(f"    out[{i}] = static_cast<{ctype}>({field});" for i,field in enumerate(fields))
    symbol=f"ob_auto_{cls}_{method}"
    return HEADER+f'''using Obj = cinema::{cls};
using Ret = {native};
static_assert(std::is_same_v<decltype(std::declval<const Obj&>().{method}()), Ret>);
using Signature = Ret (Obj::*)() const;
constexpr Signature method_ptr = static_cast<Signature>(&Obj::{method});
extern "C" int {symbol}(const Obj* self, {ctype}* out, std::uint32_t capacity) {{
    if (!self || !out || capacity < {len(fields)}) return 0;
    {value_type} value = (self->*method_ptr)();
{writes}
    return 1;
}}
'''
def select(rows,limit):
    # Round-robin by class to avoid a large class monopolizing the budget.
    groups=defaultdict(list)
    for row in rows:
        groups[row["class"]].append(row)
    out=[]
    while len(out)<limit and any(groups.values()):
        for cls in sorted(groups,key=class_priority):
            if groups[cls] and len(out)<limit:
                out.append(groups[cls].pop(0))
    return out
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--limit",type=int,default=32,choices=range(1,65))
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    report={"evidence":"real_sdk_automatic_signature_hypotheses","runtime_tested":False,
            "linked":False,"reviewed_for_invocation":False,"class_allowlist":False,"classes_scoped":0,
            "discovered":0,"attempted":0,"compiled":0,"status":"started"}
    details=[]
    try:
        from sdk_compiler.msvc_verify import trace_command,windows_args,reusable_flags,classify
        with a.archive.open("rb") as f:
            report["archive_sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
        rows,duplicates=discover(a.archive)
        report["discovered"]=len(rows)
        report["classes_scoped"]=len({r["class"] for r in rows})
        report["ambiguous_excluded"]=duplicates
        report["discovered_by_type"]=dict(Counter(x["return"] for x in rows))
        report["discovered_by_class"]=dict(Counter(x["class"] for x in rows))
        _,command=trace_command(a.build)
        flags=reusable_flags(windows_args(command))
        if not any(x.upper().startswith("/I") for x in flags):
            raise RuntimeError("no reusable native include flags")
        selected=select(rows,a.limit)
        accepted=Counter()
        rejected=Counter()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,row in enumerate(selected):
                src=root/f"probe_{i}.cpp"
                obj=root/f"probe_{i}.obj"
                src.write_text(generate(row),encoding="utf-8")
                proc=subprocess.run(["cl.exe",*flags,"/c",str(src),"/Fo"+str(obj)],
                    cwd=a.project.resolve().parent,capture_output=True,text=True,errors="replace",timeout=120)
                ok=proc.returncode==0 and obj.exists()
                reason="compiled" if ok else classify(proc.stdout+"\n"+proc.stderr)
                report["attempted"]+=1
                report["compiled"]+=int(ok)
                (accepted if ok else rejected)[row["return"] if ok else reason]+=1
                details.append({**row,"status":reason,"diagnostics":"" if ok else (proc.stdout+"\n"+proc.stderr)[-4000:]})
        report["compiled_by_type"]=dict(accepted)
        report["rejections"]=dict(rejected)
        report["status"]="compiled_candidates" if report["compiled"] else "no_candidates_compiled"
        (a.out/"automatic-candidates.private.json").write_text(json.dumps({"discovered":rows,"trials":details},indent=2),encoding="utf-8")
    except Exception as exc:
        report["status"]="infrastructure_failure"
        report["failure_type"]=type(exc).__name__
        raise
    finally:
        (a.out/"automatic-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2))
    if not report["compiled"]:
        raise SystemExit(1)
if __name__=="__main__":
    main()
