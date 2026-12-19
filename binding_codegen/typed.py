"""Generate, compile and stage typed native getters for plugin linking.

Only reviewed methods proposed by the SDK syntax inventory are eligible.
No runtime access, object ownership, or production ABI is established.
Raw native pointers below are internal plugin inputs, not remote handles.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import tempfile
from sdk_compiler.msvc_verify import trace_command, windows_args, reusable_flags, classify

# class, method, native return, wire output, argument signature
from capability_registry.scene_catalog import reviewed_getter_contracts
CONTRACTS = reviewed_getter_contracts()
WIRE = {"i32":("std::int32_t",1), "f64":("double",1),
        "vec3":("double",3), "mat12":("double",12)}

def proposed(records):
    labels=set()
    names={c[1] for c in CONTRACTS}
    for row in records:
        if "cinema.framework" not in row["header"].split("/"):
            continue
        for sym in row["symbols"]:
            if sym["kind"] not in ("function_declarator","function_definition"):
                continue
            label=sym["label"]
            for name in names:
                if re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*::)*"+re.escape(name)+r"(?:\s*\(.*)?",label.strip(),re.DOTALL):
                    labels.add(name)
    return [c for c in CONTRACTS if c[1] in labels]

def generate(contract):
    if contract not in CONTRACTS:
        raise ValueError("unreviewed contract")
    cls,method,ret,wire,args=contract
    symbol="omni_"+cls+"_"+method
    outtype,count=WIRE[wire]
    # Cinema's public aliases are resolved by the actual compiler.
    signature=", ".join("cinema::"+x for x in args)
    wireargs=", ".join(("std::int32_t" if x=="Int32" else "double")+" a"+str(i) for i,x in enumerate(args))
    actualargs=", ".join("static_cast<cinema::"+x+">(a"+str(i)+")" for i,x in enumerate(args))
    if wire=="vec3":
        fields=["value."+x for x in ("x","y","z")]
    elif wire=="mat12":
        fields=["value."+v+"."+x for v in ("off","sqmat.v1","sqmat.v2","sqmat.v3") for x in ("x","y","z")]
    else:
        fields=["value"]
    copies="\n".join(f"    out[{i}] = static_cast<{outtype}>({field});" for i,field in enumerate(fields))
    native_ret="const cinema::"+ret[6:] if ret.startswith("const ") else "cinema::"+ret
    value_type="Ret" if ret.endswith("&") else "const Ret"
    text=f'''namespace ob_{cls}_{method} {{
using Obj = cinema::{cls};
using Ret = {native_ret};
using Signature = Ret (Obj::*)({signature}) const;
constexpr Signature native_method = static_cast<Signature>(&Obj::{method});
extern "C" __declspec(dllexport) int {symbol}(const Obj* obj{", " if wireargs else ""}{wireargs}, {outtype}* out, std::uint32_t capacity) {{
    if (!obj || !out || capacity < {count}) return 0;
    {value_type} value = (obj->*native_method)({actualargs});
{copies}
    return 1;
}}
}}
'''
    return symbol,text

HEADER='#include "c4d.h"\n#include <cstdint>\n'

def scene_bindings():
    """Resolve exact reviewed native signatures referenced by Genome scene contracts."""
    from capability_registry.scene_catalog import contracts
    from capability_registry.registry import signature, key_for
    reviewed={signature(c[0],c[1],c[2],c[4]):c for c in CONTRACTS}
    result=[]
    for row in contracts():
        sig=row.get("native_readback_signature")
        if sig is None or any(k in row for k in ("native_scalar_read","native_numeric_read","native_resource_read")): continue
        contract=reviewed[sig]
        if row["related_signature_id"]!=key_for(sig) or contract[3]!="vec3" or contract[4]:
            raise ValueError("unsupported scene readback signature")
        result.append((row["opcode"],contract))
    return result

def scene_scalar_bindings():
    """Compile reviewed zero-argument Int32 getters for typed scene receivers."""
    from capability_registry.scene_catalog import contracts
    from capability_registry.registry import signature, key_for
    reviewed={signature(c[0],c[1],c[2],c[4]):c for c in CONTRACTS}
    result=[]
    for row in contracts():
        meta=row.get("native_scalar_read")
        if meta is None: continue
        sig=row["native_readback_signature"]
        c=reviewed[sig]
        if (c[0]!=meta["receiver"] or c[2:4]!=("Int32","i32") or c[4] or
            row["id"]!=key_for(sig) or row["effect"]!="read"):
            raise ValueError("unsupported scalar read binding")
        result.append((row["opcode"],c))
    return result

def scene_numeric_bindings():
    """Resolve complete Float/Matrix results and explicitly reviewed receivers."""
    from capability_registry.scene_catalog import contracts
    from capability_registry.registry import signature, key_for
    reviewed={signature(c[0],c[1],c[2],c[4]):c for c in CONTRACTS}
    result=[]
    for row in contracts():
        meta=row.get("native_numeric_read")
        if meta is None: continue
        sig=row["native_readback_signature"]
        c=reviewed[sig]
        receiver={"BaseObject":"object","BaseTime":"frame24","BaseContainer":"container"}.get(c[0])
        args=("Int32",c[2]) if receiver=="container" else ()
        if (receiver is None or receiver!=meta["receiver"] or c[3]!=meta["wire"] or
            c[3] not in ("i32","f64","mat12") or WIRE[c[3]][1]!=meta["count"] or c[4]!=args or
            (receiver=="container" and meta["parameter_type"]!=c[2]) or
            row["id"]!=key_for(sig) or row["effect"]!="read"):
            raise ValueError("unsupported numeric read binding")
        result.append((row["opcode"],c))
    return result

def scene_resource_bindings():
    """Compile reviewed borrowed const BaseObject pointers into scoped IDs."""
    from capability_registry.scene_catalog import contracts, RESOURCE_READS
    from capability_registry.registry import signature, key_for
    routes=[]
    for row in contracts():
        meta=row.get("native_resource_read")
        if meta is None: continue
        _,method=RESOURCE_READS[row["opcode"]]
        c=("BaseObject",method,"const BaseObject*","object_ref",())
        sig=signature(c[0],c[1],c[2],c[4])
        if (meta!={"method":method,"ownership":"borrowed_managed_object"} or
            row["native_readback_signature"]!=sig or row["id"]!=key_for(sig) or row["effect"]!="read"):
            raise ValueError("unsupported resource read binding")
        routes.append((row["opcode"],c))
    return routes

def scene_setters():
    from capability_registry.scene_catalog import contracts, NATIVE_SETTERS, setter_signature
    from capability_registry.registry import key_for
    routes=[]
    for row in contracts():
        if "native_setter_signature" not in row: continue
        method=NATIVE_SETTERS[row["opcode"]]
        sig=setter_signature(method)
        if row["native_setter_signature"]!=sig or row["native_setter_signature_id"]!=key_for(sig):
            raise ValueError("invalid setter identity")
        routes.append((row["opcode"],method))
    return routes

def ownership_bindings():
    """Generate compiler-checked factories from explicit lifetime contracts."""
    from capability_registry.scene_catalog import RESOURCE_FACTORIES
    lines=["namespace ob_owned {","using namespace cinema;"]
    owners=sorted({r["owner_type"] for r in RESOURCE_FACTORIES.values()})
    for owner in owners:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",owner): raise ValueError("invalid resource owner")
        lines.append(f"inline void free_{owner}({owner}*& p) {{ {owner}::Free(p); }}")
        lines.append(f"using Owned{owner} = omni::OwnedResource<{owner},free_{owner}>;")
    for row in RESOURCE_FACTORIES.values():
        name,cls,owner,args=(row[k] for k in ("name","allocator","owner_type","arguments"))
        if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",x) for x in (name,cls,*args)):
            raise ValueError("invalid factory grammar")
        declarations=", ".join(f"{a} a{i}" for i,a in enumerate(args))
        values=", ".join(f"a{i}" for i in range(len(args)))
        lines.extend([f"inline Owned{owner} allocate_{name}({declarations}) {{",
                      f"    static_assert(std::is_same_v<decltype({cls}::Alloc({values})),{cls}*>);",
                      f"    static_assert(std::is_convertible_v<{cls}*,{owner}*>);",
                      f"    return Owned{owner}({cls}::Alloc({values}));","}"])
    return "\n".join(lines+["}"])+"\n"

def native_reader_table(contracts):
    """One typed dispatch table keyed by exact SDK signature, not scene opcode."""
    from capability_registry.registry import signature
    unique=list(dict.fromkeys(contracts))
    receivers=list(dict.fromkeys(c[0] for c in unique))
    lines=["namespace ob_native {",
        "using Receivers = std::variant<"+", ".join("const cinema::"+c+"*" for c in receivers)+">;",
        "using Route = omni::native_call::Route<Receivers>;",
        "inline constexpr Route routes[] = {"]
    for cls,method,ret,wire,args in unique:
        out,count=WIRE[wire]
        if any(a not in ("Int32","Float") for a in args):raise ValueError("unsupported native reader ABI argument")
        types=["std::int32_t" if a=="Int32" else "double" for a in args]
        binding=", ".join(["ob_scene_"+cls+"_"+method+"::omni_"+cls+"_"+method,"cinema::"+cls,out,str(count),*types])
        lines.append(f'    {{"{signature(cls,method,ret,args)}", &omni::native_call::Binding<{binding}>::invoke<Receivers>}},')
    lines+=["};","template<class Out,std::size_t Count>",
            "inline bool read(std::string_view signature,const Receivers& receiver,std::initializer_list<omni::native_call::Scalar> args,Out* out,std::size_t capacity) {",
            "    return omni::native_call::copy_read<Out,Count>(std::span<const Route>(routes),signature,receiver,args,out,capacity);",
            "}","}"]
    return "\n".join(lines)+"\n"

def native_writer_table(setters):
    from capability_registry.scene_catalog import setter_signature
    lines=["namespace ob_native {",
        "using MutableReceivers = std::variant<cinema::BaseObject*>;",
        "using WriteRoute = omni::native_call::WriteRoute<MutableReceivers>;",
        "using Setter = void (cinema::BaseObject::*)(const cinema::Vector&);"]
    for _,method in setters:
        lines.extend([f"inline bool write_{method}(cinema::BaseObject* object,const omni::native_call::VectorValue& value) {{",
            f"    constexpr auto method=static_cast<Setter>(&cinema::BaseObject::{method});",
            "    (object->*method)(cinema::Vector(value[0],value[1],value[2]));","    return true;","}"])
    lines.append("inline constexpr WriteRoute writes[] = {")
    for _,method in setters:
        lines.append(f'    {{"{setter_signature(method)}", &omni::native_call::WriteBinding<write_{method}, cinema::BaseObject, omni::native_call::VectorValue>::invoke<MutableReceivers>}},')
    lines+=["};",
        "inline bool write(std::string_view signature,cinema::BaseObject* object,const omni::native_call::VectorValue& value) {",
        "    const std::array<omni::native_call::Scalar,1> args{value};",
        "    return omni::native_call::dispatch_write(std::span<const WriteRoute>(writes),signature,MutableReceivers{object},args)==omni::native_call::Status::ok;",
        "}","}"]
    return "\n".join(lines)+"\n"

def native_borrowed_table(routes):
    from capability_registry.registry import signature
    lines=["namespace ob_native {",
        "using ResourceGetter = const cinema::BaseObject* (cinema::BaseObject::*)() const;",
        "using BorrowedRoute = omni::native_call::BorrowedRoute<Receivers,cinema::BaseObject>;",
        "inline constexpr BorrowedRoute borrowed[] = {"]
    for _,c in routes:
        sig=signature(c[0],c[1],c[2],c[4])
        lines.append(f'    {{"{sig}", &omni::native_call::BorrowedBinding<static_cast<ResourceGetter>(&cinema::BaseObject::{c[1]}), cinema::BaseObject, cinema::BaseObject>::invoke<Receivers>}},')
    lines+=["};","template<class Resolver>",
        "inline bool read_borrowed(std::string_view signature,const cinema::BaseObject* object,Resolver resolve,std::uint32_t& result) {",
        "    return omni::native_call::dispatch_borrowed(std::span<const BorrowedRoute>(borrowed),signature,Receivers{object},resolve,result)==omni::native_call::Status::ok;",
        "}","}"]
    return "\n".join(lines)+"\n"

def scene_header():
    """Generate exact typed getter/setter bindings and vector codec dispatch."""
    from capability_registry.scene_catalog import contracts, vector_codec, SCENE_LIMIT
    from capability_registry.registry import signature
    def native_read(c,receiver,args,out,capacity):
        typ,count=WIRE[c[3]]
        return f'ob_native::read<{typ},{count}>("{signature(c[0],c[1],c[2],c[4])}",{receiver},{{{args}}},{out},{capacity})'
    routes=scene_bindings()
    scalar_routes=scene_scalar_bindings()
    numeric_routes=scene_numeric_bindings()
    resource_routes=scene_resource_bindings()
    setters=scene_setters()
    wrappers=[]
    for contract in dict.fromkeys(c for _,c in routes+scalar_routes+numeric_routes):
        symbol,text=generate(contract)
        ns="ob_"+contract[0]+"_"+contract[1]
        wrappers.append(text.replace("namespace "+ns, "namespace ob_scene_"+contract[0]+"_"+contract[1]).replace('extern "C" __declspec(dllexport) int '+symbol,'inline int '+symbol))
    lines=["namespace ob_scene {",f"constexpr std::uint32_t scene_limit = {SCENE_LIMIT};","inline bool readback(std::uint32_t opcode,const cinema::BaseObject* object,double* out) {","    switch(opcode) {"]
    for op,c in routes:
        lines.append(f"    case {op}: return {native_read(c,'object','','out','3')};")
    from capability_registry.scene_catalog import setter_signature
    lines+=["    default: return false;","    }","}","inline std::string_view setter(std::uint32_t opcode) {","    switch(opcode) {"]
    for op,method in setters:
        lines.append(f'    case {op}: return "{setter_signature(method)}";')
    lines+=["    default: return {};","    }","}","inline bool codec(std::uint32_t opcode,omni::SceneVectorCodec& out) {","    switch(opcode) {"]
    rows={r["opcode"]:r for r in contracts()}
    for op,_ in routes:
        _,c=vector_codec(rows[op])
        lo,hi=c["minimum"]+c["bias"],c["maximum"]+c["bias"]
        lines.append(f"    case {op}: out={{{lo},{hi},{c['bias']},{c['factor']}}}; return true;")
    lines+=["    default: return false;","    }","}"]
    lines+=["enum class ScalarReadStatus { ok, invalid, stale, uncertain };",
            "inline bool scalar_operation(std::uint32_t opcode) {","    switch(opcode) {"]
    lines.extend(f"    case {op}:" for op,_ in scalar_routes)
    lines+=["        return true;","    default: return false;","    }","}",
            "inline ScalarReadStatus scalar_read(std::uint32_t opcode,const cinema::BaseDocument* doc,const cinema::BaseObject* object,std::uint32_t kind,std::uint32_t id,std::uint32_t& out) {",
            "    std::int32_t value=0;","    switch(opcode) {"]
    for op,c in scalar_routes:
        meta=rows[op]["native_scalar_read"]
        cls,method=c[:2]
        lines.append(f"    case {op}:")
        if meta["kinds"] is None:
            lines.append("        if(id || !doc) return ScalarReadStatus::invalid;")
            receiver="doc"
        else:
            lines.append("        if(!id) return ScalarReadStatus::invalid;")
            lines.append("        if(!object) return ScalarReadStatus::stale;")
            check=" && ".join(f"kind!={k}" for k in meta["kinds"])
            lines.append(f"        if({check}) return ScalarReadStatus::invalid;")
            receiver=f"static_cast<const cinema::{cls}*>(object)"
        lines.append(f"        if(!{native_read(c,receiver,'','&value','1')} || value<{meta['minimum']} || value>{meta['maximum']}) return ScalarReadStatus::uncertain;")
        lines+=["        break;"]
    lines+=["    default: return ScalarReadStatus::invalid;","    }","    out=static_cast<std::uint32_t>(value);","    return ScalarReadStatus::ok;","}"]
    lines+=["inline bool numeric_operation(std::uint32_t opcode) {","    switch(opcode) {"]
    lines.extend(f"    case {op}:" for op,_ in numeric_routes)
    lines+=["        return true;","    default: return false;","    }","}",
            "inline ScalarReadStatus numeric_read(std::uint32_t opcode,const cinema::BaseObject* object,std::uint32_t id,std::uint32_t frame,std::array<double,12>& values,std::uint32_t& count) {",
            "    switch(opcode) {"]
    for op,c in numeric_routes:
        meta=rows[op]["native_numeric_read"]
        cls,method=c[:2]
        lines.append(f"    case {op}: {{")
        if meta["receiver"]=="object":
            lines+=["        if(!id || frame) return ScalarReadStatus::invalid;",
                    "        if(!object) return ScalarReadStatus::stale;"]
            receiver="object"
        elif meta["receiver"]=="frame24":
            lines+=["        if(id || frame>240) return ScalarReadStatus::invalid;",
                    "        const cinema::BaseTime time(static_cast<cinema::Int32>(frame),24);"]
            receiver="&time"
        else:
            real="true" if c[2]=="Float" else "false"
            dtype="DA_REAL" if c[2]=="Float" else "DA_LONG"
            lines+=["        if(!id) return ScalarReadStatus::invalid;",
                    "        if(!object) return ScalarReadStatus::stale;",
                    "        ScalarParameter p{};",
                    f"        if(!stored_parameter(frame) || !scalar_parameter(frame,p) || object->GetType()!=p.kind || p.real!={real}) return ScalarReadStatus::invalid;",
                    "        const auto* container=object->GetDataInstance();",
                    "        if(!container) return ScalarReadStatus::uncertain;",
                    "        const auto* data=container->GetDataPointer(p.id);",
                    f"        if(!data || data->GetType()!={dtype}) return ScalarReadStatus::invalid;",
                    "        count=1;"]
            if c[3]=="i32":
                lines+=["        std::int32_t value=0;",
                        f"        if(!{native_read(c,'container','std::int32_t(p.id),std::int32_t(-1)','&value','1')}) return ScalarReadStatus::uncertain;",
                        "        values[0]=static_cast<double>(value);"]
            else:
                lines.append(f"        if(!{native_read(c,'container','std::int32_t(p.id),-1.0','values.data()','1')}) return ScalarReadStatus::uncertain;")
            lines+=["        if(!std::isfinite(values[0]) || values[0]*p.factor<p.minimum-1e-5 || values[0]*p.factor>p.maximum+1e-5) return ScalarReadStatus::uncertain;",
                    "        return ScalarReadStatus::ok;","    }"]
            continue
        lines.append(f"        count={meta['count']};")
        lines.append(f"        if(!{native_read(c,receiver,'','values.data()','count')}) return ScalarReadStatus::uncertain;")
        lines.append(f"        for(std::uint32_t i=0;i<count;++i) if(!std::isfinite(values[i]) || values[i]<{meta['minimum']} || values[i]>{meta['maximum']}) return ScalarReadStatus::uncertain;")
        lines+=["        return ScalarReadStatus::ok;","    }"]
    lines+=["    default: return ScalarReadStatus::invalid;","    }","}"]
    lines+=["inline bool resource_operation(std::uint32_t opcode) {","    switch(opcode) {"]
    lines.extend(f"    case {op}:" for op,_ in resource_routes)
    lines+=["        return true;","    default: return false;","    }","}",
            "inline std::string_view resource_getter(std::uint32_t opcode) {","    switch(opcode) {"]
    for op,c in resource_routes:
        lines.append(f'    case {op}: return "{signature(c[0],c[1],c[2],c[4])}";')
    lines+=["    default: return {};","    }","}","}"]
    return "#pragma once\n// Generated by binding_codegen.typed.scene_header; do not edit.\n"+HEADER+'#include "omni_scene_vector_codec.h"\n#include "omni_generated_scalar_parameters.h"\n#include <cmath>\n#include <type_traits>\n#include "omni_owned_resource.h"\n#include "omni_native_call.h"\n'+ownership_bindings()+"".join(wrappers)+native_reader_table([c for _,c in routes+scalar_routes+numeric_routes])+native_writer_table(setters)+native_borrowed_table(resource_routes)+"\n".join(lines)+"\n"


def scalar_parameter_header():
    from capability_registry.scene_catalog import SCALAR_PARAMETERS, PARAMETERS, parameter_path, CONTAINER_PARAMETERS
    lines=["#pragma once","// Generated by binding_codegen.typed.scalar_parameter_header; do not edit.",'#include "c4d.h"','#include "omni_parameter_value.h"',"#include <cstdint>","namespace ob_scene {","using namespace cinema;","struct ScalarParameter { Int32 kind, id; bool real; std::uint32_t minimum, maximum, factor; };",f"constexpr std::uint32_t scalar_selector_limit = {max(p['selector'] for p in SCALAR_PARAMETERS.values())};","inline bool scalar_parameter(std::uint32_t selector,ScalarParameter& out) {","    switch(selector) {"]
    for p in SCALAR_PARAMETERS.values():
        if p["native_type"] not in ("Float","Int32"): raise ValueError("unsupported scalar parameter")
        real="true" if p["native_type"]=="Float" else "false"
        lines.append(f"    case {p['selector']}: out={{{p['object_symbol']},{p['sdk_symbol']},{real},{p['minimum']},{p['maximum']},{p['factor']}}}; return true;")
    lines+=["    default: return false;","    }","}",
            "inline bool stored_parameter(std::uint32_t selector) {",
            "    return "+" || ".join(f"selector=={SCALAR_PARAMETERS[name]['selector']}" for name in sorted(CONTAINER_PARAMETERS))+";",
            "}",
            "struct DescriptionParameter { Int32 kind=0; std::array<omni::ParameterLevel,16> path{}; std::size_t depth=0; };",
            f"constexpr std::uint32_t description_selector_limit = {max(p['selector'] for p in PARAMETERS.values())};",
            "inline bool description_parameter(std::uint32_t selector,DescriptionParameter& out) {","    switch(selector) {"]
    for p in PARAMETERS.values():
        path=parameter_path(p)
        if not 1<=len(path)<=16: raise ValueError("invalid reviewed description depth")
        for ident,dtype,creator in path:
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*",ident) or not re.fullmatch(r"DTYPE_[A-Z0-9_]+",dtype) or type(creator) is not int or not -1<=creator<=2147483647:
                raise ValueError("invalid reviewed description level")
        values=" ".join(f"out.path[{i}]={{{ident},{dtype},{creator}}};" for i,(ident,dtype,creator) in enumerate(path))
        lines.append(f"    case {p['selector']}: out={{}}; out.kind={p['object_symbol']}; out.depth={len(path)}; {values} return true;")
    lines+=["    default: return false;","    }","}","}"]
    return "\n".join(lines)+"\n"

def transaction_policy_header():
    from capability_registry.scene_catalog import TRANSACTION_WRITES, TRANSACTION_READS
    lines=["#pragma once","// Generated from Genome transaction policy; do not edit.","#include <cstdint>","namespace ob_scene {","inline bool transaction_allows(std::uint32_t opcode) {","    switch(opcode) {"]
    lines.extend(f"    case {op}:" for op in sorted(TRANSACTION_WRITES|TRANSACTION_READS))
    lines+=["        return true;","    default: return false;","    }","}","}"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--index",type=Path,required=True)
    p.add_argument("--module-source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    report={"evidence":"real_sdk_typed_binding_compile","runtime_tested":False,
            "link_verified":False,"proposals":0,"compiled":0,"compiled_by_wire":{},
            "rejections":{},"status":"started"}
    def save():
        (a.out/"typed-binding-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    try:
        _,command=trace_command(a.build)
        flags=reusable_flags(windows_args(command))
        if not any(x.upper().startswith("/I") for x in flags):
            raise RuntimeError("native compiler include flags missing")
        candidates=proposed(json.loads(a.index.read_text(encoding="utf-8")))
        report["proposals"]=len(candidates)
        accepted,details=[],[]
        types,rejections=Counter(),Counter()
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp)
            for contract in candidates:
                symbol,text=generate(contract)
                src=temp/(symbol+".cpp")
                obj=temp/(symbol+".obj")
                src.write_text(HEADER+text,encoding="utf-8")
                r=subprocess.run(["cl.exe",*flags,"/c",str(src),"/Fo"+str(obj)],
                    cwd=a.project.resolve().parent,capture_output=True,text=True,errors="replace",timeout=120)
                ok=r.returncode==0 and obj.is_file()
                reason="compiled" if ok else classify(r.stdout+"\n"+r.stderr)
                details.append({"symbol":symbol,"wire":contract[3],"status":reason,
                    "diagnostics":"" if ok else (r.stdout+"\n"+r.stderr)[-5000:]})
                if ok:
                    accepted.append((symbol,text,contract[3]))
                    types[contract[3]]+=1
                else:
                    rejections[reason]+=1
        report.update(compiled=len(accepted),compiled_by_wire=dict(types),rejections=dict(rejections))
        (a.out/"typed-details.private.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
        if not accepted:
            raise RuntimeError("No typed bindings compiled")
        source=a.module_source.resolve()
        if source.name!="main.cpp" or not source.is_file():
            raise RuntimeError("Native module source missing")
        header=source.parent/"omnibridge_generated.h"
        header.write_text(HEADER+"\n".join(x[1] for x in accepted),encoding="utf-8")
        original=source.read_text(encoding="utf-8-sig")
        include='#include "omnibridge_generated.h"'
        if include not in original:
            source.write_text(original+"\n"+include+"\n",encoding="utf-8")
        (a.out/"expected-exports.private.json").write_text(json.dumps([x[0] for x in accepted]),encoding="utf-8")
        report["status"]="compiled_and_staged_for_link"
    except Exception as exc:
        report["status"]="failed"
        report["failure"]=str(exc)
        raise
    finally:
        save()
        print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
