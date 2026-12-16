"""Additional reviewed direct Python SDK signature families.

No caller-selected SDK name, no feature operation, no automatic admission.
The manifest is JSON-native; trusted semantic callbacks are separate from
the generated signature identity and are installed by the local embedding.
"""
import re
from capability_registry.registry import key_for

FAMILY=re.compile(r"[a-z][a-z0-9_]{0,63}")
TOKEN=re.compile(r"[A-Za-z0-9_.:-]{1,128}")
SYMBOL=re.compile(r"(?:c4d|maxon)(?:\.[A-Za-z][A-Za-z0-9_]*){1,5}")
METHOD=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
SCALARS={"integer","float","boolean","text","vector","matrix","time_seconds",
         "node_path","asset_id","integer_array","vector_array","null","port_direction","wire_mask"}
def reference(kind,prefix):
    return type(kind) is str and kind.startswith(prefix+":") and FAMILY.fullmatch(kind[len(prefix)+1:]) is not None

def codec(kind):
    from capability_registry.external_catalog import IDENT,VECTOR
    from copy import deepcopy
    num={"type":"number","minimum":-1e9,"maximum":1e9}
    integer={"type":"integer","minimum":-2147483648,"maximum":2147483647}
    rows={"integer":integer,"float":num,"boolean":{"type":"boolean"},
          "text":{"type":"string","maxLength":4096},"vector":VECTOR,
          "matrix":{"type":"array","minItems":12,"maxItems":12,"items":num},
          "time_seconds":{"type":"number","minimum":-100000,"maximum":100000},
          "node_path":{"type":"string","minLength":0,"maxLength":512},
          "asset_id":{"type":"string","minLength":1,"maxLength":512},
          "integer_array":{"type":"array","minItems":0,"maxItems":4096,"items":integer},
          "vector_array":{"type":"array","minItems":0,"maxItems":4096,"items":VECTOR},
          "null":{"type":"null"},"port_direction":{"type":"string","enum":["INPUT","OUTPUT"]},
          "wire_mask":{"type":"string","enum":["all"]}}
    if reference(kind,"resource"):return deepcopy(IDENT)
    if kind not in rows:raise ValueError("unsupported native call codec")
    return deepcopy(rows[kind])

def compile_calls(policy):
    if type(policy) not in (list,tuple) or len(policy)>1024:raise ValueError("native call policy budget")
    rows=[];seen=set()
    for item in policy:
        fields={"receiver","declaring_type","method","call_kind","arguments","result","effect","review_id","journal"}
        if type(item) is not dict or set(item)!=fields:raise ValueError("native call policy fields")
        receiver,decl,method,call_kind,args,result,effect,review,journal=(item[k] for k in
            ("receiver","declaring_type","method","call_kind","arguments","result","effect","review_id","journal"))
        if (type(receiver) is not str or not FAMILY.fullmatch(receiver) or type(decl) is not str or not SYMBOL.fullmatch(decl) or
            call_kind not in ("instance","static","constructor") or
            type(method) is not str or (method!="__init__" if call_kind=="constructor" else not METHOD.fullmatch(method)) or
            type(args) is not list or len(args)>8 or any(type(k) is not str or (k not in SCALARS and not reference(k,"resource")) for k in args) or
            type(result) is not str or (result not in SCALARS|{"void"} and not reference(result,"resource") and not reference(result,"resource_array") and not reference(result,"owned")) or
            effect not in ("read","write") or type(review) is not str or not TOKEN.fullmatch(review)):
            raise ValueError("unsupported native call contract")
        if effect=="read":
            if journal is not None or call_kind=="constructor" or reference(result,"owned") or result=="void":
                raise ValueError("native read effect/lifetime")
        elif type(journal) is not str or not TOKEN.fullmatch(journal):
            raise ValueError("native write requires durable journal")
        if reference(result,"resource_array") and effect!="read":raise ValueError("borrowed array requires read effect")
        if call_kind=="constructor" and not reference(result,"owned"):raise ValueError("constructor ownership required")
        if reference(result,"owned") and (effect!="write" or call_kind=="instance"):
            raise ValueError("owned factory requires reviewed transfer")
        signature=decl+"."+method+"("+",".join(args)+")->"+result
        ident=key_for("sdk.python.call.v1:"+call_kind+":"+signature)
        if ident in seen:raise ValueError("duplicate native signature")
        seen.add(ident)
        from capability_registry.external_catalog import IDENT
        schema={"receiver_id":IDENT,**{"a"+str(i):codec(kind) for i,kind in enumerate(args)}}
        rows.append({**item,"id":ident,"signature":signature,"name":"sdk."+decl+"."+method,
            "kind":"native_signature","native_call_family":True,"description":"Reviewed native SDK "+signature,
            "execution_strategy":"sdk_python","runtime_enabled":False,"review_scope":"isolated_external_document",
            "local_review_id":review,"ownership":("detached_transfer" if reference(result,"owned") else
                "borrowed_scoped_result" if reference(result,"resource") or reference(result,"resource_array") else "copied_value"),
            "input_schema":{"type":"object","properties":schema,"required":list(schema),"additionalProperties":False},
            "output_schema":{"type":"object"}})
    return rows
