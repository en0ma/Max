"""Connect discovered wrappers to the shared C++ native invocation ABI.

This generates candidate dispatch entries, not permission or receiver resolution.
The disposable probe never exposes a remote invocation endpoint.
"""
from auto_discovery.synthesize import TYPES
from parameter_synthesis.synthesize import schema
from capability_registry.registry import key_for,signature

# Reuse existing typed ABI. Other families remain explicitly unsupported.
RECEIVERS=("BaseObject","PointObject","PolygonObject","BaseDocument","BaseTime","BaseContainer")
ARG_TYPES={"Int32":"std::int32_t","Float":"double","Float64":"double"}
RESULT_TYPES={("std::int32_t",1),("double",1),("double",3),("double",12)}

def describe(row):
    src=row["source"]
    cls,method,ret=src["class"],src["method"],src["return"]
    if row["family"]=="zero":
        args=[];sig=signature(cls,method,ret,())
        effect="read"
    elif row["family"]=="args":
        d=schema(src);sig=d["native_signature"];args=src["args"];effect=d["effect"]
    else:raise ValueError("unknown binding family")
    if row["id"]!=key_for(sig) or row["signature"]!=sig:raise ValueError("candidate identity mismatch")
    if effect!="read" or cls not in RECEIVERS or any(a not in ARG_TYPES for a in args):
        return None
    wire,fields=TYPES[ret]
    if (wire,len(fields)) not in RESULT_TYPES:return None
    return {"id":row["id"],"signature":sig,"receiver":cls,"arguments":[ARG_TYPES[a] for a in args],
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
        'using Receivers = std::variant<'+', '.join("const cinema::"+cls+"*" for cls in RECEIVERS)+'>;',
        'using Route = omni::native_call::Route<Receivers>;',
        f'inline constexpr std::array<Route,{len(supported)}> routes = {{{{']
    for row in supported:
        symbol=row["symbol"]
        args=", ".join([symbol+"::"+symbol,"cinema::"+row["receiver"],row["result_type"],str(row["components"]),*row["arguments"]])
        lines.append(f'    {{"{row["id"]}", &omni::native_call::Binding<{args}>::invoke<Receivers>}},')
    lines.extend(['}};',
        '// Owner code must independently resolve and authorize the receiver.',
        'inline omni::native_call::Status invoke(std::string_view id,const Receivers& receiver,',
        '    std::span<const omni::native_call::Scalar> args,omni::native_call::Result& result) {',
        '    return omni::native_call::dispatch(std::span<const Route>(routes),id,receiver,args,result);',
        '}','}'])
    return "\n".join(lines)+"\n",supported
