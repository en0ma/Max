"""Generate a reviewed owner-side native reader policy for a local SDK build.

The pre-link policy pins the archive and signature; the resulting binary must
still be independently linked, hashed and admitted by the host. No agent can
supply this policy through a request.
"""
import hashlib
from binding_codegen.discovery_dispatch import RECEIVER_KINDS
import json
from capability_registry.native_admission import bounds,REVIEW,INT64_KINDS

def i64_literal(value):
    return "(-9223372036854775807LL-1)" if int(value)==-(2**63) else str(int(value))+"LL"

def bound_kind(kind):
    return "double" if kind.endswith(("VectorValue","MatrixValue")) else kind

def argument_policy(kind,limits):
    value={"std::int32_t":"integer","bool":"boolean","double":"real","float":"real",
           "omni::native_call::Int64Value":"wide",
           "omni::native_call::VectorValue":"real","omni::native_call::MatrixValue":"real"}[kind]
    count=3 if kind.endswith("VectorValue") else 12 if kind.endswith("MatrixValue") else 1
    lo,hi=limits
    if value=="wide":return f'ArgumentPolicy{{Value::wide,1,0,0,{i64_literal(lo)},{i64_literal(hi)}}}'
    return f'ArgumentPolicy{{Value::{value},{count},{float(lo)!r},{float(hi)!r}}}'

def policy_digest(archive_sha256,reviews):
    return hashlib.sha256(json.dumps({"archive_sha256":archive_sha256,"reviews":reviews},
        sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()
from capability_registry.scene_catalog import contracts,SCENE_LIMIT

def generate(bindings,manifest,archive_sha256,mutations=()):
    if (type(manifest) is not dict or set(manifest)!={"schema_version","archive_sha256","reviews"}
        or manifest["schema_version"]!=1 or manifest["archive_sha256"]!=archive_sha256):
        raise ValueError("invalid owner review manifest")
    items=manifest["reviews"]
    if type(items) is not list or len(items)>1024:raise ValueError("owner review limit")
    available={r["id"]:r for r in bindings}
    writable={r["id"]:r for r in mutations}
    from capability_registry.contextual import rows as contextual_rows
    from capability_registry.external import rows as external_rows
    existing={r["id"] for r in contracts()}|{r["id"] for r in contextual_rows()}|{r["id"] for r in external_rows()}
    seen=set();reviews=[]
    for item in items:
        if type(item) is dict and item.get("guard")=="value_write":
            from capability_registry.native_mutation_review import describe_review
            reviewed=describe_review(item,writable,available,existing)
            if reviewed["id"] in seen:raise ValueError("duplicate owner review")
            seen.add(reviewed["id"]);reviews.append(reviewed)
            continue
        if type(item) is not dict or set(item)!={"id","signature","review_id","argument_bounds","result_bounds","guard"}:
            raise ValueError("invalid owner review")
        ident=item["id"]
        if type(ident) is not str or ident in seen or ident in existing or ident not in available:
            raise ValueError("unknown, duplicate or existing managed signature")
        binding=available[ident]
        if (binding["signature"]!=item["signature"] or type(item["review_id"]) is not str
            or not REVIEW.fullmatch(item["review_id"])):
            raise ValueError("owner review identity mismatch")
        receiver=binding["receiver"];args=binding["arguments"];guard=item["guard"]
        if receiver not in RECEIVER_KINDS:
            raise ValueError("unsupported owner receiver")
        is_buffer=binding.get("projection")=="counted_slice"
        if is_buffer:
            shape=(binding["result_type"],binding["components"])
            if not ((guard=="point_buffer" and receiver in ("PointObject","PolygonObject","SplineObject","LineObject") and shape==("real_buffer",3)) or
                    (guard=="polygon_buffer" and receiver=="PolygonObject" and shape==("index_buffer",4)) or
                    (guard=="segment_buffer" and receiver in ("SplineObject","LineObject") and shape==("index_buffer",2)) or
                    (guard=="tangent_buffer" and receiver=="SplineObject" and shape==("real_buffer",6))):
                raise ValueError("reviewed buffer count relation required")
        elif not ((args==[] and guard=="none") or
                (args==["std::int32_t"] and ((guard=="point_index" and receiver in ("PointObject","PolygonObject","SplineObject","LineObject")) or
                (guard=="polygon_index" and receiver=="PolygonObject"))) or
                (bool(args) and guard=="bounded_values")):
            raise ValueError("unsupported contextual guard")
        limits=item["argument_bounds"]
        if type(limits) is not list or len(limits)!=len(args):raise ValueError("owner argument bounds")
        limits=[list(bounds(pair,bound_kind(kind))) for pair,kind in zip(limits,args)]
        if guard in ("point_index","polygon_index") and limits[0][0]<0:raise ValueError("negative index bounds")
        if is_buffer:
            if limits[0][0]<0 or limits[1][0]<1 or limits[1][1]>4096//binding["components"]:
                raise ValueError("invalid buffer slice bounds")
            result=list(bounds(item["result_bounds"],"double" if binding["result_type"]=="real_buffer" else "std::int32_t"))
        elif binding["result_type"]=="managed_resource":
            if binding.get("target") not in RECEIVER_KINDS:
                raise ValueError("unsupported borrowed target resolver")
            result=list(bounds(item["result_bounds"],"std::int32_t"))
            if result!=[0,SCENE_LIMIT]:raise ValueError("borrowed result requires full managed identity bounds")
        else:result=list(bounds(item["result_bounds"],binding["result_type"]))
        reviews.append({**item,"argument_bounds":limits,"result_bounds":result,
                        "receiver":receiver,"components":binding["components"],"result_type":binding["result_type"]})
        seen.add(ident)
    reviews.sort(key=lambda r:r["id"])
    reads=[r for r in reviews if r["guard"]!="value_write"]
    writes=[r for r in reviews if r["guard"]=="value_write"]
    lines=['#pragma once','#include "omni_discovery_link_probe.h"','#include "omni_discovery_owner_policy.h"',
           'namespace ob_discovered {','using namespace omni::discovery_owner;',
           f'inline constexpr std::array<Policy,{len(reads)}> policies = {{{{']
    for row in reads:
        receiver=RECEIVER_KINDS[row["receiver"]]
        lo,hi=row["argument_bounds"][0] if row["guard"] in ("point_index","polygon_index") else (0,0)
        outlo,outhi=row["result_bounds"]
        kind={"std::int32_t":"integer","std::uint8_t":"boolean","double":"real","float":"real","std::int64_t":"wide","managed_resource":"resource","real_buffer":"real_buffer","index_buffer":"index_buffer"}[row["result_type"]]
        wide=(i64_literal(outlo),i64_literal(outhi)) if kind=="wide" else ("0","0")
        if kind=="wide":outlo,outhi=0,0
        args=available[row["id"]]["arguments"]
        policies=", ".join(argument_policy(k,b) for k,b in zip(args,row["argument_bounds"])) if row["guard"] in ("bounded_values","point_buffer","polygon_buffer","segment_buffer","tangent_buffer") else ""
        count=len(args) if row["guard"] in ("bounded_values","point_buffer","polygon_buffer","segment_buffer","tangent_buffer") else 0
        lines.append(f'    {{"{row["id"]}", Receiver::{receiver}, Guard::{row["guard"]}, Value::{kind}, {row["components"]}, {lo}, {hi}, {float(outlo)!r}, {float(outhi)!r}, {wide[0]}, {wide[1]}, {count}, {{{policies}}}}},')
    lines.extend(['}};',f'inline constexpr std::array<MutationPolicy,{len(writes)}> mutations = {{{{'])
    for row in writes:
        lo,hi=row["argument_bounds"][0]
        outlo,outhi=row["result_bounds"]
        kind="integer" if row["result_type"]=="std::int32_t" else "real"
        lines.append(f'    {{"{row["id"]}","{row["readback_id"]}", Value::{kind}, {row["components"]}, {float(lo)!r}, {float(hi)!r}, {float(outlo)!r}, {float(outhi)!r}}},')
    marker=policy_digest(archive_sha256,reviews)
    lines.extend(['}};',f'inline constexpr std::string_view policy_marker="{marker}";','}',f'extern "C" __declspec(dllexport) int ob_owner_{marker}() {{ return 1; }}'])
    return "\n".join(lines)+"\n",reviews
