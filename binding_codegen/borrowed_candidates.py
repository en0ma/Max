"""Discover exact const SDK methods returning a single class pointer.

A pointer-shaped result is only a lifetime hypothesis. Generate a typed
owner-local binding, never a pointer-valued wire/export result. Compile/link
evidence cannot supply the resource membership or retention policy.
"""
from collections import defaultdict
from pathlib import PurePosixPath
import re
import zipfile
from auto_discovery.synthesize import declaration_source,conditional_access_unknown,HEADER,IDENT,NAME,spelling,candidate_class,native_type
from parameter_synthesis.synthesize import parse_arg
from capability_registry.registry import key_for

# The existing ABI can represent these scalar families without narrowing.
ARGS={"Bool":("bool","std::uint8_t"),"bool":("bool","std::uint8_t"),
      "Int32":("std::int32_t","std::int32_t"),"Int64":("omni::native_call::Int64Value","std::int64_t"),
      "Float":("double","double"),"Float64":("double","double")}
for kind in tuple(ARGS):ARGS["const "+kind+"&"]=ARGS[kind]

def classes_and_rows(raw,root,header):
    stack=[root];classes=set();rows=[]
    while stack:
        node=stack.pop();stack.extend(reversed(node.named_children))
        if node.type not in ("class_specifier","struct_specifier"):continue
        name=node.child_by_field_name("name");body=node.child_by_field_name("body")
        if name is None:continue
        cls=spelling(raw,name)
        if not candidate_class(raw,node,cls):continue
        classes.add(cls)
        if body is None:continue
        access="private" if node.type=="class_specifier" else "public"
        for child in body.named_children:
            if child.type=="access_specifier":
                access=spelling(raw,child).strip().rstrip(":");continue
            if child.type.startswith("preproc_"):
                if conditional_access_unknown(child):access="unknown"
                continue
            if access!="public" or child.has_error or child.type not in ("field_declaration","declaration","function_definition"):continue
            if any(x.type in ("storage_class_specifier","attribute_declaration","attribute_specifier","explicit_function_specifier") for x in child.named_children):continue
            typ=child.child_by_field_name("type");decl=child.child_by_field_name("declarator")
            if typ is None or decl is None or decl.type!="pointer_declarator":continue
            ret=spelling(raw,typ).strip().removeprefix("cinema::")
            qual=[spelling(raw,x).strip() for x in child.named_children if x.type=="type_qualifier"]
            if not IDENT.fullmatch(ret) or qual not in ([],["const"]):continue
            nested=next((x for x in decl.named_children if x.type=="function_declarator"),None)
            if nested is None or raw[decl.start_byte:nested.start_byte].decode("utf-8","replace").strip()!="*":continue
            method=nested.child_by_field_name("declarator");params=nested.child_by_field_name("parameters")
            if method is None or params is None or method.type not in ("identifier","field_identifier"):continue
            m=spelling(raw,method)
            if not NAME.fullmatch(m) or raw[params.end_byte:nested.end_byte].decode("utf-8","replace").strip() not in ("const","const noexcept"):continue
            if len(params.named_children)>6:continue
            args=[parse_arg(raw,p) for p in params.named_children]
            if any(a not in ARGS for a in args):continue
            rows.append({"class":cls,"method":m,"return":("const " if qual else "")+ret+"*",
                         "target":ret,"args":args,"header":header,"line":child.start_point.row+1})
    return classes,rows

BUFFER_ELEMENTS={"Vector":("real_buffer",3),"CPolygon":("index_buffer",4),
                 "Tangent":("real_buffer",6),"Segment":("index_buffer",2)}

def buffer_candidate(row):
    return (not row["args"] and row["return"]=="const "+row["target"]+"*" and
            ((row["target"]=="Vector" and row["class"] in ("PointObject","PolygonObject","SplineObject","LineObject")) or
             (row["target"]=="CPolygon" and row["class"]=="PolygonObject") or
             (row["class"]=="LineObject" and row["target"]=="Segment") or
             (row["class"]=="SplineObject" and row["target"] in ("Segment","Tangent"))))

def discover(archive):
    from tree_sitter import Language,Parser
    import tree_sitter_cpp
    parser=Parser(Language(tree_sitter_cpp.language()));classes=set();rows=[]
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            if "cinema.framework" not in path.parts or path.suffix.lower() not in (".h",".hpp",".hxx",".inl"):continue
            raw=declaration_source(z.read(name))
            types,found=classes_and_rows(raw,parser.parse(raw).root_node,name)
            classes.update(types);rows.extend(found)
    groups=defaultdict(list)
    for row in rows:
        if row["target"] in classes or buffer_candidate(row):
            groups[(row["class"],row["method"],tuple(row["args"]))].append(row)
    return [v[0] for _,v in sorted(groups.items()) if len(v)==1],sum(len(v)>1 for v in groups.values())

def schema(row):
    cls,m,ret,target,args=(row[k] for k in ("class","method","return","target","args"))
    if (not IDENT.fullmatch(cls) or not IDENT.fullmatch(target) or not NAME.fullmatch(m) or
        ret not in (target+"*","const "+target+"*") or len(args)>6 or any(a not in ARGS for a in args)):
        raise ValueError("invalid borrowed-result signature")
    sig=cls+"::"+m+"("+",".join(args)+") const -> "+ret
    if buffer_candidate(row):
        kind,width=BUFFER_ELEMENTS[target]
        return {"native_signature":sig,"receiver_type":cls,"effect":"read","parameters":[],
            "result":{"native_type":ret,"wire_element":kind,"components_per_element":width,
                      "ownership":"counted_buffer_hypothesis","native_pointer_on_wire":False},
            "requirements":["exact_member_pointer_compilation","owner_thread","reviewed_count_relation","bounded_slice","runtime_verification"],
            "generator":"automatic_counted_buffer_candidate","runtime_enabled":False}
    return {"native_signature":sig,"receiver_type":cls,"effect":"read",
            "parameters":[{"name":"a"+str(i),"native_type":a,"wire_element":ARGS[a][1],"components":1} for i,a in enumerate(args)],
            "result":{"native_type":ret,"wire_element":"scoped_resource_id","resource_type":target,
                      "ownership":"borrowed_result_hypothesis","nullable":True,"native_pointer_on_wire":False},
            "requirements":["exact_member_pointer_compilation","owner_thread","reviewed_receiver_context",
                            "reviewed_result_membership","mutation_epoch","runtime_verification"],
            "generator":"automatic_borrowed_result_candidate","runtime_enabled":False}

def generate(row):
    desc=schema(row)
    cls,m,ret,target,args=(row[k] for k in ("class","method","return","target","args"))
    symbol="ob_batch_"+key_for(desc["native_signature"])[3:]
    typed=[];exported=[];native=[];adapted=[];checks=[]
    for i,a in enumerate(args):
        name="a"+str(i);kind,wire=ARGS[a]
        typed.append(kind+" "+name);exported.append(wire+" "+name)
        base=a[6:-1] if a.startswith("const ") else a
        value=name+".value" if kind.endswith("Int64Value") else name
        native.append("static_cast<"+native_type(base)+">("+value+")")
        if kind=="bool":
            checks.append("    if ("+name+">1) return 0;")
            adapted.append(name+"!=0")
        elif kind.endswith("Int64Value"):adapted.append(kind+"{"+name+"}")
        else:adapted.append(name)
    suffix=lambda items:(", "+", ".join(items)) if items else ""
    buffer=""
    if buffer_candidate(row):
        kind,width=BUFFER_ELEMENTS[target]
        codec="RealBuffer" if kind=="real_buffer" else "IndexBuffer"
        fields={"Vector":"p.x,p.y,p.z","CPolygon":"p.a,p.b,p.c,p.d",
                "Segment":"p.cnt,p.closed?1:0",
                "Tangent":"p.vl.x,p.vl.y,p.vl.z,p.vr.x,p.vr.y,p.vr.z"}[target]
        buffer=f"""inline std::array<{"double" if kind=="real_buffer" else "std::int32_t"},{width}> copy_element(const Target& p) {{return {{{fields}}};}}
using CountedBinding = omni::native_call::CountedBufferBinding<borrow,copy_element,Obj,omni::native_call::{codec},{width}>;
"""
    return HEADER+f'''using Obj = cinema::{cls};
using Target = cinema::{target};
using Signature = {native_type(ret)} (Obj::*)({", ".join(native_type(a) for a in args)}) const;
constexpr Signature method_ptr = static_cast<Signature>(&Obj::{m});
inline const Target* borrow(const Obj* self{suffix(typed)}) {{
    return (self->*method_ptr)({", ".join(native)});
}}
// The owner must supply live membership/lifetime resolution before use.
using ScopedBinding = omni::native_call::ScopedBorrowedBinding<borrow,Obj,Target{suffix([ARGS[a][0] for a in args])}>;
{buffer}// Compile/link evidence export has no native pointer result.
extern "C" int {symbol}(const Obj* self{suffix(exported)}) {{
    if (!self) return 0;
{chr(10).join(checks)}
    return borrow(self{suffix(adapted)}) ? 1 : 0;
}}
'''
