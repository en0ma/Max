"""Discover parameterized const readers and mutable void setter candidates.

A syntax candidate is not a runtime capability. Only independent compilation
is attempted; nothing in this module is linked, registered, or invoked.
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

from auto_discovery.synthesize import declaration_source,conditional_access_unknown,IDENT, TYPES, NAME, HEADER, spelling, result_declarator, native_type, candidate_class, class_priority

MUTATION_NAME=re.compile(r"^Set[A-Za-z0-9_]+$")
INPUTS = {
    "Bool": ("std::uint8_t",1), "bool": ("std::uint8_t",1),
    "Int32": ("std::int32_t",1), "Int64": ("std::int64_t",1),
    "UInt32": ("std::uint32_t",1), "UInt64": ("std::uint64_t",1),
    "Float": ("double",1), "Float64": ("double",1), "Float32": ("float",1),
    "Vector": ("double",3), "const Vector&": ("double",3),
    "Matrix": ("double",12), "const Matrix&": ("double",12),
}
# Copy scalar const-reference arguments into wrapper-owned temporaries.
for _type in tuple(INPUTS):
    if not _type.startswith("const "):
        INPUTS["const "+_type+"&"]=INPUTS[_type]

# Const receiver-family pointers may be investigated as borrowed inputs.
# The native C++ argument is NOT a wire pointer. A future runtime route
# needs reviewed resource resolution, lifetime and document membership.
RESOURCE_INPUTS={"const "+kind+"*" for kind in (
    "BaseList2D","GeListNode","BaseObject","BaseDocument","BaseMaterial",
    "PointObject","PolygonObject","SplineObject")}

def native(t):
    return native_type(t)

def parse_arg(raw,node):
    if node.type not in ("parameter_declaration","optional_parameter_declaration") or node.has_error:
        return None
    t=node.child_by_field_name("type")
    d=node.child_by_field_name("declarator")
    if not t:
        return None
    name=spelling(raw,t).strip().removeprefix("cinema::")
    qualifiers=[spelling(raw,x).strip() for x in node.named_children if x.type=="type_qualifier"]
    if d and d.type in ("pointer_declarator","abstract_pointer_declarator"):
        text=spelling(raw,d).strip()
        candidate="const "+name+"*"
        if qualifiers!=["const"] or candidate not in RESOURCE_INPUTS or not re.fullmatch(r"\*\s*(?:[A-Za-z_]\w*)?",text):
            return None
        return candidate
    if d and d.type in ("reference_declarator","abstract_reference_declarator"):
        text=spelling(raw,d).strip()
        if name not in INPUTS or qualifiers!=["const"] or not re.fullmatch(r"&\s*(?:[A-Za-z_]\w*)?",text):
            return None
        name="const "+name+"&"
    elif qualifiers or (d and d.type not in ("identifier","field_identifier")):
        return None
    return name if name in INPUTS else None

def records(raw,root,header):
    stack=[root]
    while stack:
        node=stack.pop()
        stack.extend(reversed(node.named_children))
        if node.type not in ("class_specifier","struct_specifier"):
            continue
        n=node.child_by_field_name("name")
        b=node.child_by_field_name("body")
        if not n or not b:
            continue
        cls=spelling(raw,n)
        if not candidate_class(raw,node,cls):
            continue
        access="private" if node.type=="class_specifier" else "public"
        for child in b.named_children:
            if child.type=="access_specifier":
                access=spelling(raw,child).strip().rstrip(":")
                continue
            if child.type.startswith("preproc_"):
                if conditional_access_unknown(child):access="unknown"
                continue
            if child.type not in ("field_declaration","declaration","function_definition") or access!="public" or child.has_error:
                continue
            ret,d=result_declarator(raw,child)
            if d is None:
                # Direct void setters only: no pointer results, ref-qualified
                # methods, static calls or complex return declarators.
                typ=child.child_by_field_name("type")
                decl=child.child_by_field_name("declarator")
                if (typ is None or spelling(raw,typ)!="void" or decl is None or
                    decl.type!="function_declarator" or any(x.type=="type_qualifier" for x in child.named_children)):
                    continue
                ret,d="void",decl
            if any(x.type in ("storage_class_specifier","attribute_declaration",
                              "attribute_specifier","explicit_function_specifier") for x in child.named_children):
                continue
            m=d.child_by_field_name("declarator")
            p=d.child_by_field_name("parameters")
            if not m or not p or m.type not in ("identifier","field_identifier"):
                continue
            method=spelling(raw,m)
            tail=raw[p.end_byte:d.end_byte].decode("utf-8","replace").strip()
            if ret=="void":
                if not MUTATION_NAME.fullmatch(method) or tail not in ("","noexcept"): continue
            elif not NAME.fullmatch(method) or ret not in TYPES or tail not in ("const","const noexcept"):
                continue
            if not 1<=len(p.named_children)<=6:
                continue
            args=tuple(parse_arg(raw,x) for x in p.named_children)
            if None in args or (ret=="void" and any(a in RESOURCE_INPUTS for a in args)):
                continue
            yield {"class":cls,"method":method,"return":ret,"args":list(args),"header":header,
                   "line":child.start_point.row+1,"effect":"write" if ret=="void" else "read"}

def key(row):
    return (row["class"],row["method"],tuple(row["args"]),row.get("effect","read"))
def discover(archive):
    from tree_sitter import Language,Parser
    import tree_sitter_cpp
    parser=Parser(Language(tree_sitter_cpp.language()))
    grouped=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            if "cinema.framework" not in path.parts or path.suffix.lower() not in (".h",".hpp",".hxx",".inl"):
                continue
            raw=declaration_source(z.read(name))
            for r in records(raw,parser.parse(raw).root_node,name):
                grouped[key(r)].append(r)
    # Different argument signatures are valid overload candidates; duplicate
    # exact signatures are excluded, including conflicting preprocessing branches.
    return [v[0] for _,v in sorted(grouped.items()) if len(v)==1],sum(len(v)>1 for v in grouped.values())

def schema(row):
    cls,m,ret,args=row["class"],row["method"],row["return"],row["args"]
    effect=row.get("effect","read")
    write=effect=="write"
    if (not IDENT.fullmatch(cls) or not 1<=len(args)<=6 or any(a not in INPUTS and a not in RESOURCE_INPUTS for a in args) or
        (write and (ret!="void" or not MUTATION_NAME.fullmatch(m) or any(a in RESOURCE_INPUTS for a in args))) or
        (not write and (effect!="read" or not NAME.fullmatch(m) or ret not in TYPES))):
        raise ValueError("unsupported signature")
    signature=cls+"::"+m+"("+",".join(args)+")"+("" if write else " const")+" -> "+ret
    sid=hashlib.sha256(signature.encode()).hexdigest()[:24]
    parameters=[]
    for i,a in enumerate(args):
        item={"name":"a"+str(i),"native_type":a}
        if a in RESOURCE_INPUTS:
            item.update(wire_element="scoped_resource_id",components=1,nullable=False,
                        ownership="borrowed_input_hypothesis",resource_type=a[6:-1],
                        native_pointer_on_wire=False)
        else:item.update(wire_element=INPUTS[a][0],components=INPUTS[a][1])
        parameters.append(item)
    return {"id":"obp_"+sid,"native_signature":signature,"effect":effect,
            "parameters":parameters,
            "result":{"native_type":"void","components":0} if write else {"native_type":ret,"wire_element":TYPES[ret][0],"components":len(TYPES[ret][1])},
            "evidence":"syntax_candidate","runtime_enabled":False,
            "requirements":["valid_host_object","owner_thread","semantic_review","runtime_verification"]+
                (["reviewed_mutation_policy","undo","independent_readback"] if write else [])+
                (["trusted_scoped_resource_resolution","borrowed_lifetime_review","reviewed_document_context","retention_review"]
                    if any(a in RESOURCE_INPUTS for a in args) else [])}

def generate(row):
    desc=schema(row)
    cls,m,ret,args=row["class"],row["method"],row["return"],row["args"]
    write=desc["effect"]=="write"
    ctype,fields=(None,()) if write else TYPES[ret]
    params=[]; checks=[]; locals_=[]; calls=[]
    for i,a in enumerate(args):
        name=f"a{i}"
        if a in RESOURCE_INPUTS:
            # Only a trusted native caller could supply a resolved pointer.
            # This generated object is compile-only and never linked/routed.
            params.append(f"{native(a)} {name}")
            checks.append(f"    if (!{name}) return 0;")
            calls.append(name)
            continue
        wire,size=INPUTS[a]
        if size==3:
            params += [f"double {name}x",f"double {name}y",f"double {name}z"]
            locals_.append(f"    const cinema::Vector {name}({name}x, {name}y, {name}z);")
            calls.append(name)
        elif size==12:
            fields12=[v+x for v in ("off","v1","v2","v3") for x in "xyz"]
            params.extend(f"double {name}{f}" for f in fields12)
            vectors=[f"cinema::Vector({', '.join(name+v+x for x in 'xyz')})" for v in ("off","v1","v2","v3")]
            locals_.append(f"    const cinema::Matrix {name}({', '.join(vectors)});")
            calls.append(name)
        else:
            params.append(f"{wire} {name}")
            scalar=a[6:-1] if a.startswith("const ") else a
            if scalar in ("Bool","bool"):
                checks.append(f"    if ({name} > 1) return 0;")
            if a.startswith("const "):
                locals_.append(f"    const {native(scalar)} {name}_native = static_cast<{native(scalar)}>({name});")
                calls.append(name+"_native")
            else:
                calls.append(f"static_cast<{native(a)}>({name})")
    signature=", ".join(native(x) for x in args)
    if write:
        body="\n".join(checks+locals_)
        return HEADER+f'''using Obj = cinema::{cls};
using Signature = void (Obj::*)({signature});
constexpr Signature method_ptr = static_cast<Signature>(&Obj::{m});
// Compile-only: this call has no semantic verification or undo policy.
extern "C" int {desc["id"]}(Obj* self, {", ".join(params)}) {{
    if (!self) return 0;
{body}
    (self->*method_ptr)({", ".join(calls)});
    return 1;
}}
'''
    writes="\n".join(f"    out[{i}] = static_cast<{ctype}>({f});" for i,f in enumerate(fields))
    body="\n".join(checks+locals_)
    value_type="Ret" if ret.endswith("&") else "const Ret"
    return HEADER+f'''using Obj = cinema::{cls};
using Ret = {native(ret)};
using Signature = Ret (Obj::*)({signature}) const;
constexpr Signature method_ptr = static_cast<Signature>(&Obj::{m});
extern "C" int {desc["id"]}(const Obj* self, {", ".join(params)}, {ctype}* out, std::uint32_t capacity) {{
    if (!self || !out || capacity < {len(fields)}) return 0;
{body}
    {value_type} value = (self->*method_ptr)({", ".join(calls)});
{writes}
    return 1;
}}
'''
def select(rows,limit):
    groups=defaultdict(list)
    for r in rows:
        resource=any(a in RESOURCE_INPUTS for a in r["args"])
        groups[(r.get("effect","read"),r["class"],len(r["args"]),resource)].append(r)
    result=[]
    # Reserve one trial for the distinct borrowed-input family if present,
    # without treating it as safe to invoke. Other trials remain round-robin.
    resource_keys=sorted((k for k in groups if k[3]),key=lambda k:(class_priority(k[1]),k[2]))
    if resource_keys and limit>=3:
        result.append(groups[resource_keys[0]].pop(0))
    queues={effect:[k for k in sorted(groups,key=lambda k:(class_priority(k[1]),k[2],k[3])) if k[0]==effect and groups[k]] for effect in ("read","write")}
    while len(result)<limit and any(groups.values()):
        for effect in ("read","write"):
            keys=queues[effect]
            if keys and len(result)<limit:
                k=keys.pop(0)
                result.append(groups[k].pop(0))
                if groups[k]: keys.append(k)
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--limit",type=int,default=24,choices=range(1,65))
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    report={"evidence":"real_sdk_parameterized_compile_only","runtime_enabled":False,"linked":False,
            "discovered":0,"attempted":0,"compiled":0,"status":"started"}
    details=[]
    try:
        from sdk_compiler.msvc_verify import trace_command,windows_args,reusable_flags,classify
        rows,dup=discover(a.archive)
        report.update(discovered=len(rows),ambiguous_excluded=dup,
                      discovered_by_arity=dict(Counter(len(r["args"]) for r in rows)),
                      discovered_by_effect=dict(Counter(r["effect"] for r in rows)),
                      discovered_with_resource_inputs=sum(any(a in RESOURCE_INPUTS for a in r["args"]) for r in rows))
        _,command=trace_command(a.build)
        flags=reusable_flags(windows_args(command))
        if not any(x.upper().startswith("/I") for x in flags):
            raise RuntimeError("native compiler include flags missing")
        counts,rejects,compiled_effects=Counter(),Counter(),Counter()
        resource_trials=resource_compiled=0
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp)
            for row in select(rows,a.limit):
                desc=schema(row)
                src=temp/(desc["id"]+".cpp")
                obj=temp/(desc["id"]+".obj")
                src.write_text(generate(row),encoding="utf-8")
                r=subprocess.run(["cl.exe",*flags,"/c",str(src),"/Fo"+str(obj)],
                    cwd=a.project.resolve().parent,capture_output=True,text=True,errors="replace",timeout=120)
                ok=r.returncode==0 and obj.exists()
                reason="compiled_object_only" if ok else classify(r.stdout+"\n"+r.stderr)
                desc["evidence"]=reason
                details.append({"schema":desc,"source":row,"diagnostics":"" if ok else (r.stdout+"\n"+r.stderr)[-4000:]})
                report["attempted"]+=1
                report["compiled"]+=int(ok)
                if any(a in RESOURCE_INPUTS for a in row["args"]):
                    resource_trials+=1;resource_compiled+=int(ok)
                if ok: compiled_effects[row["effect"]]+=1
                (counts if ok else rejects)[len(row["args"]) if ok else reason]+=1
        report.update(compiled_by_arity=dict(counts),compiled_by_effect=dict(compiled_effects),rejections=dict(rejects),
                      resource_input_trials=resource_trials,resource_input_compiled=resource_compiled)
        report["status"]="compiled_candidates" if report["compiled"] else "no_candidates_compiled"
    except Exception as exc:
        report["status"]="infrastructure_failure"
        report["failure_type"]=type(exc).__name__
        raise
    finally:
        (a.out/"parameter-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        (a.out/"parameter-schemas.private.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2))
    if not report["compiled"]:
        raise SystemExit(1)
if __name__=="__main__":
    main()
