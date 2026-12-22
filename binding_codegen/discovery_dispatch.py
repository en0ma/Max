"""Connect discovered wrappers to the shared C++ native invocation ABI.

This generates candidate dispatch entries, not permission or receiver resolution.
The disposable probe never exposes a remote invocation endpoint.
"""
from auto_discovery.synthesize import TYPES
from parameter_synthesis.synthesize import schema
from capability_registry.registry import key_for,signature

# The installed owner has explicit receiver resolvers. This is not a
# discovery filter: object-compiled signatures determine the remaining types.
# Retain the owner types even when an empty review table is staged.
OWNER_RECEIVERS=("BaseObject","PointObject","PolygonObject")
RECEIVER_KINDS={"BaseObject":"object","PointObject":"point","PolygonObject":"polygon",
                "BaseMaterial":"material","Material":"standard_material","BaseList2D":"list_node","SplineObject":"spline","LineObject":"line","CameraObject":"camera",
                "InstanceObject":"instance","GeListNode":"list_member","C4DAtom":"atom"}
MEMBERSHIP_RECEIVERS=tuple(k for k in RECEIVER_KINDS if k!="C4DAtom")
ARG_TYPES={"Int32":"std::int32_t","Float":"double","Float64":"double",
           "Bool":"bool","bool":"bool","Int64":"omni::native_call::Int64Value"}
# Compound wrappers use a separate adapter family to expand copied values.
COMPOUND_TYPES={**ARG_TYPES,"Vector":"omni::native_call::VectorValue","Matrix":"omni::native_call::MatrixValue"}
for _type in tuple(COMPOUND_TYPES):
    COMPOUND_TYPES["const "+_type+"&"]=COMPOUND_TYPES[_type]
RESULT_TYPES={("std::int32_t",1),("double",1),("double",3),("double",12),
              ("std::uint8_t",1),("std::int64_t",1),("float",1)}

def receiver_types(bindings):
    return sorted(set(OWNER_RECEIVERS)|{r["receiver"] for r in bindings})

def adapter(kind):
    return kind not in ("std::int32_t","double")

def abi_arguments(kind,name):
    if kind=="bool":return ["static_cast<std::uint8_t>("+name+")"]
    if kind=="omni::native_call::Int64Value":return [name+".value"]
    count=3 if kind.endswith("VectorValue") else 12 if kind.endswith("MatrixValue") else 1
    return [name] if count==1 else [f"{name}[{j}]" for j in range(count)]

# Float32 readers project exactly representable binary64 values. Keep
# mutation admission separate until paired Float32 readback is reviewed.
READER_TYPES={**COMPOUND_TYPES,"Float32":"float","const Float32&":"float"}

def describe(row):
    if row["family"] in ("factory","borrowed"):return None # resource ownership is not a copied-value reader
    src=row["source"]
    cls,method,ret=src["class"],src["method"],src["return"]
    if row["family"]=="zero":
        args=[];sig=signature(cls,method,ret,())
        effect="read"
    elif row["family"]=="args":
        d=schema(src);sig=d["native_signature"];args=src["args"];effect=d["effect"]
    else:raise ValueError("unknown binding family")
    if row["id"]!=key_for(sig) or row["signature"]!=sig:raise ValueError("candidate identity mismatch")
    if effect!="read" or any(a not in READER_TYPES for a in args):
        return None
    wire,fields=TYPES[ret]
    if (wire,len(fields)) not in RESULT_TYPES:return None
    return {"id":row["id"],"signature":sig,"receiver":cls,"arguments":[READER_TYPES[a] for a in args],
            "result_type":wire,"components":len(fields),"symbol":"ob_batch_"+row["id"][3:]}

def generate(rows):
    supported=[];seen=set()
    for row in rows:
        if row["id"] in seen:raise ValueError("duplicate binding candidate")
        seen.add(row["id"])
        candidate=describe(row)
        if candidate is not None:supported.append(candidate)
    supported.sort(key=lambda r:r["id"])
    lines=['#include "omni_native_call.h"','namespace ob_discovered {',
        'using Receivers = std::variant<'+', '.join("const cinema::"+cls+"*" for cls in receiver_types(supported))+'>;',
        'using Route = omni::native_call::Route<Receivers>;']
    # The object-compiled wrapper ABI flattens vector/matrix arguments.
    # Reuse the existing typed argument variant and adapt only the ABI.
    for row in supported:
        if not any(adapter(kind) for kind in row["arguments"]):continue
        token=row["id"][3:];symbol=row["symbol"];declarations=[];arguments=[]
        for i,kind in enumerate(row["arguments"]):
            name="a"+str(i)
            declarations.append(kind+" "+name)
            arguments.extend(abi_arguments(kind,name))
        lines.append(f'inline bool read_{token}(const cinema::{row["receiver"]}* self, '+", ".join(declarations)+
            f', {row["result_type"]}* out, std::uint32_t capacity) {{')
        lines.append(f'    return {symbol}::{symbol}(self, '+", ".join(arguments)+', out, capacity)!=0;')
        lines.append('}')
    lines.append(f'inline constexpr std::array<Route,{len(supported)}> routes = {{{{')
    for row in supported:
        symbol=row["symbol"]
        target="read_"+row["id"][3:] if any(adapter(kind) for kind in row["arguments"]) else symbol+"::"+symbol
        args=", ".join([target,"cinema::"+row["receiver"],row["result_type"],str(row["components"]),*row["arguments"]])
        lines.append(f'    {{"{row["id"]}", &omni::native_call::Binding<{args}>::invoke<Receivers>}},')
    lines.extend(['}};',
        '// Owner code must independently resolve and authorize the receiver.',
        'inline omni::native_call::Status invoke(std::string_view id,const Receivers& receiver,',
        '    std::span<const omni::native_call::Scalar> args,omni::native_call::Result& result) {',
        '    return omni::native_call::dispatch(std::span<const Route>(routes),id,receiver,args,result);',
        '}','}'])
    return "\n".join(lines)+"\n",supported


def describe_mutation(row):
    """Derive a typed void-setter adapter, not a runtime authorization."""
    src=row["source"]
    if row["family"]!="args":return None
    desc=schema(src);sig=desc["native_signature"]
    if row["id"]!=key_for(sig) or row["signature"]!=sig:raise ValueError("candidate identity mismatch")
    if desc["effect"]!="write" or any(a not in COMPOUND_TYPES for a in src["args"]):
        return None
    return {"id":row["id"],"signature":sig,"receiver":src["class"],
            "arguments":[COMPOUND_TYPES[a] for a in src["args"]],
            "symbol":"ob_batch_"+row["id"][3:],"effect":"write","runtime_enabled":False}

def generate_mutations(rows):
    supported=[];seen=set()
    for row in rows:
        if row["id"] in seen:raise ValueError("duplicate mutation candidate")
        seen.add(row["id"])
        desc=describe_mutation(row)
        if desc is not None:supported.append(desc)
    supported.sort(key=lambda r:r["id"])
    lines=['#include "omni_native_call.h"','namespace ob_discovered_mutation {',
        'using Receivers = std::variant<'+', '.join("cinema::"+cls+"*" for cls in receiver_types(supported))+'>;',
        'using Route = omni::native_call::WriteRoute<Receivers>;']
    for row in supported:
        token=row["id"][3:];symbol=row["symbol"]
        declarations=[];arguments=[]
        for i,kind in enumerate(row["arguments"]):
            name="a"+str(i)
            declarations.append(kind+" "+name)
            arguments.extend(abi_arguments(kind,name))
        lines.append(f'inline bool invoke_{token}(cinema::{row["receiver"]}* self, '+", ".join(declarations)+') {')
        lines.append(f'    return {symbol}::{symbol}(self, '+", ".join(arguments)+')!=0;')
        lines.append('}')
    lines.append(f'inline constexpr std::array<Route,{len(supported)}> routes = {{{{')
    for row in supported:
        args=", ".join(["invoke_"+row["id"][3:],"cinema::"+row["receiver"],*row["arguments"]])
        lines.append(f'    {{"{row["id"]}", &omni::native_call::WriteBinding<{args}>::invoke<Receivers>}},')
    lines.extend(['}};',
        'inline omni::native_call::Status invoke(std::string_view id,const Receivers& receiver,',
        '    std::span<const omni::native_call::Scalar> args) {',
        '    return omni::native_call::dispatch_write(std::span<const Route>(routes),id,receiver,args);',
        '}','}'])
    return "\n".join(lines)+"\n",supported

# These are owner-resolver families, not a per-method allowlist. Other class
# pointer candidates still receive compile/link evidence, not runtime routes.
def describe_borrowed(row):
    if row["family"]!="borrowed":return None
    from binding_codegen.borrowed_candidates import schema as borrowed_schema,ARGS
    src=row["source"];sig=borrowed_schema(src)["native_signature"]
    if row["signature"]!=sig or row["id"]!=key_for(sig):raise ValueError("borrowed identity mismatch")
    if src["class"] not in MEMBERSHIP_RECEIVERS or src["target"] not in MEMBERSHIP_RECEIVERS:return None
    return {"id":row["id"],"signature":sig,"receiver":src["class"],
        "arguments":[ARGS[a][0] for a in src["args"]],"result_type":"managed_resource",
        "components":1,"target":src["target"],"symbol":"ob_batch_"+row["id"][3:]}

def generate_borrowed(rows):
    bindings=[r for row in rows if (r:=describe_borrowed(row)) is not None]
    if len({r["id"] for r in bindings})!=len(bindings):raise ValueError("duplicate borrowed binding")
    bindings.sort(key=lambda r:r["id"])
    lines=['#include "omni_native_call.h"','namespace ob_discovered_borrowed {',
        'using Receivers = std::variant<'+', '.join("const cinema::"+cls+"*" for cls in receiver_types(bindings))+'>;',
        'template<class Resolver> inline omni::native_call::Status invoke(std::string_view id,const Receivers& receiver,',
        '    std::span<const omni::native_call::Scalar> args,Resolver resolve,omni::native_call::Result& result) {',
        '    (void)id;(void)receiver;(void)args;(void)resolve;(void)result;']
    for row in bindings:
        lines.append(f'    if(id=="{row["id"]}")return {row["symbol"]}::ScopedBinding::invoke(receiver,args,resolve,result);')
    lines.extend(['    return omni::native_call::Status::unknown_signature;','}','}'])
    return "\n".join(lines)+"\n",bindings

def describe_buffer(row):
    if row["family"]!="borrowed":return None
    from binding_codegen.borrowed_candidates import buffer_candidate,BUFFER_ELEMENTS,schema as borrowed_schema
    src=row["source"]
    if not buffer_candidate(src):return None
    sig=borrowed_schema(src)["native_signature"]
    if row["signature"]!=sig or row["id"]!=key_for(sig):raise ValueError("buffer signature mismatch")
    kind,width=BUFFER_ELEMENTS[src["target"]]
    # Offset/count are bounded projections of the pointer result, not C++
    # arguments. The explicit owner review must attest its count relation.
    return {"id":row["id"],"signature":sig,"receiver":src["class"],
        "arguments":["std::int32_t","std::int32_t"],"result_type":kind,"components":width,
        "symbol":"ob_batch_"+row["id"][3:],"projection":"counted_slice"}

def generate_buffers(rows):
    bindings=sorted([r for row in rows if (r:=describe_buffer(row)) is not None],key=lambda r:r["id"])
    if len({r["id"] for r in bindings})!=len(bindings):raise ValueError("duplicate buffer binding")
    lines=['#include "omni_native_call.h"','namespace ob_discovered_buffer {',
        'using Receivers = std::variant<'+', '.join("const cinema::"+cls+"*" for cls in receiver_types(bindings))+'>;',
        'inline omni::native_call::Status invoke(std::string_view id,const Receivers& receiver,',
        '    std::span<const omni::native_call::Scalar> args,std::int32_t live_count,omni::native_call::Result& result) {',
        '    (void)id;(void)receiver;(void)args;(void)live_count;(void)result;']
    for row in bindings:
        lines.append(f'    if(id=="{row["id"]}")return {row["symbol"]}::CountedBinding::invoke(receiver,args,live_count,result);')
    lines.extend(['    return omni::native_call::Status::unknown_signature;','}','}'])
    return "\n".join(lines)+"\n",bindings
