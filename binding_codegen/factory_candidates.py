"""Compile-only hypotheses for SDK static allocation/free signature pairs.

Finding an Alloc/Free-shaped pair does not establish ownership, context or
safe runtime behavior. The existing batch compiler and disposable linker
verify exact function pointer types. No runtime dispatcher entry is emitted.
"""
from collections import defaultdict
from pathlib import PurePosixPath
import re
import zipfile
from auto_discovery.synthesize import declaration_source,conditional_access_unknown,HEADER,IDENT,candidate_class,spelling,native_type
from parameter_synthesis.synthesize import INPUTS,parse_arg

FACTORY=re.compile(r"(?:Alloc|Create)[A-Za-z0-9_]*")
def records(raw,root,header):
    stack=[root]
    while stack:
        node=stack.pop();stack.extend(reversed(node.named_children))
        if node.type not in ("class_specifier","struct_specifier"):continue
        name=node.child_by_field_name("name");body=node.child_by_field_name("body")
        if name is None or body is None:continue
        cls=spelling(raw,name)
        if not candidate_class(raw,node,cls):continue
        access="private" if node.type=="class_specifier" else "public"
        found=[];free_count=0
        for child in body.named_children:
            if child.type=="access_specifier":
                access=spelling(raw,child).strip().rstrip(":");continue
            if child.type.startswith("preproc_"):
                if conditional_access_unknown(child):access="unknown"
                continue
            if access!="public" or child.has_error or child.type not in ("field_declaration","declaration","function_definition"):continue
            static=[spelling(raw,x).strip() for x in child.named_children if x.type=="storage_class_specifier"]
            if static!=["static"]:continue
            if any(x.type in ("type_qualifier","attribute_declaration","attribute_specifier") for x in child.named_children):continue
            typ=child.child_by_field_name("type");decl=child.child_by_field_name("declarator")
            if typ is None or decl is None:continue
            ret=spelling(raw,typ).strip().removeprefix("cinema::")
            pointer=decl.type=="pointer_declarator"
            if pointer:
                if not spelling(raw,decl).strip().startswith("*") or spelling(raw,decl).strip().startswith("**"):continue
                decl=next((x for x in decl.named_children if x.type=="function_declarator"),None)
            if decl is None or decl.type!="function_declarator":continue
            method=decl.child_by_field_name("declarator");params=decl.child_by_field_name("parameters")
            if method is None or params is None or method.type not in ("identifier","field_identifier"):continue
            m=spelling(raw,method)
            if raw[params.end_byte:decl.end_byte].decode("utf-8","replace").strip() not in ("","noexcept"):continue
            if ret=="void" and not pointer and m=="Free":
                # Exactly one same-class T*& parameter. No const/other
                # receiver or default argument is accepted.
                if re.fullmatch(r"\(\s*(?:cinema::)?"+re.escape(cls)+r"\s*\*\s*&\s*(?:[A-Za-z_]\w*)?\s*\)",spelling(raw,params)):
                    free_count+=1
                continue
            if not pointer or ret!=cls or not FACTORY.fullmatch(m) or len(params.named_children)>6:continue
            args=[parse_arg(raw,p) for p in params.named_children]
            if any(a not in INPUTS for a in args):continue
            found.append({"class":cls,"method":m,"return":cls+"*","args":args,"header":header,
                          "line":child.start_point.row+1,"release":"Free"})
        if free_count==1:yield from found

def discover(archive):
    from tree_sitter import Language,Parser
    import tree_sitter_cpp
    parser=Parser(Language(tree_sitter_cpp.language()));groups=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            if "cinema.framework" not in path.parts or path.suffix.lower() not in (".h",".hpp",".hxx",".inl"):continue
            raw=declaration_source(z.read(name))
            for row in records(raw,parser.parse(raw).root_node,name):
                groups[(row["class"],row["method"],tuple(row["args"]))].append(row)
    return [rows[0] for _,rows in sorted(groups.items()) if len(rows)==1],sum(len(rows)>1 for rows in groups.values())

def schema(row):
    cls,m,args=row["class"],row["method"],row["args"]
    if not IDENT.fullmatch(cls) or not FACTORY.fullmatch(m) or len(args)>6 or any(a not in INPUTS for a in args) or row["return"]!=cls+"*" or row["release"]!="Free":
        raise ValueError("invalid static factory hypothesis")
    signature=cls+"::"+m+"("+",".join(args)+") static -> "+cls+"*"
    return {"native_signature":signature,"receiver_type":cls,"effect":"write",
            "parameters":[{"name":"a"+str(i),"native_type":a,"wire_element":INPUTS[a][0],"components":INPUTS[a][1]} for i,a in enumerate(args)],
            "result":{"native_type":cls+"*","wire_element":"scoped_resource_id","ownership":"detached_owned_hypothesis",
                      "native_pointer_on_wire":False,"release_signature":cls+"::Free("+cls+"*&) static -> void"},
            "requirements":["exact_static_factory_and_release_compilation","explicit_ownership_review","owner_thread",
                "document_context","reviewed_transfer_and_independent_readback","runtime_verification"],
            "generator":"automatic_static_factory_candidate","runtime_enabled":False}

def generate(row):
    desc=schema(row)
    cls,m,args=row["class"],row["method"],row["args"]
    from capability_registry.registry import key_for
    symbol="ob_batch_"+key_for(desc["native_signature"])[3:]
    params=[];locals_=[];calls=[]
    for i,a in enumerate(args):
        name="a"+str(i);wire,size=INPUTS[a]
        if size in (3,12):
            suffixes=list("xyz") if size==3 else [v+x for v in ("off","v1","v2","v3") for x in "xyz"]
            params.extend("double "+name+s for s in suffixes)
            if size==3:expr="cinema::Vector("+", ".join(name+x for x in suffixes)+")"
            else:expr="cinema::Matrix("+", ".join("cinema::Vector("+", ".join(name+v+x for x in "xyz")+")" for v in ("off","v1","v2","v3"))+")"
            locals_.append("    const auto "+name+" = "+expr+";");calls.append(name)
        else:
            params.append(wire+" "+name)
            base=a[6:-1] if a.startswith("const ") else a
            if base in ("Bool","bool"):locals_.append("    if ("+name+" > 1) return 0;")
            locals_.append("    const auto "+name+"_native = static_cast<"+native_type(base)+">("+name+");")
            calls.append(name+"_native")
    return HEADER+f"""using Obj = cinema::{cls};
using Factory = Obj* (*)({", ".join(native_type(a) for a in args)});
using Release = void (*)(Obj*&);
constexpr Factory factory_ptr = static_cast<Factory>(&Obj::{m});
constexpr Release release_ptr = static_cast<Release>(&Obj::Free);
// Disposable compile/link probe only. No owner/runtime route is installed.
// Native pointer never leaves the generated wrapper.
extern "C" int {symbol}({", ".join(params)}) {{
{chr(10).join(locals_)}
    omni::OwnedResource<Obj,release_ptr> detached(factory_ptr({", ".join(calls)}));
    return detached ? 1 : 0;
}}
"""
