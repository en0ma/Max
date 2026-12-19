"""Join compiler-resolved declarations to the Genome without promoting routes."""
import re
from capability_registry.registry import key_for

def canonical(row):
    # Only match exact supported direct member spellings; desugared types
    # remain evidence, not assumed equivalence with SDK public aliases.
    if (row.get("kind")!="CXXMethodDecl" or row.get("access")!="public" or
        row.get("static") or row.get("deleted") or row.get("variadic")):
        return None
    method,owner=row.get("name",""),row.get("class","")
    if not all(re.fullmatch(r"[A-Za-z_]\w*",s) for s in (method,owner)): return None
    pattern=r"((?:const )?(?:cinema::)?[A-Za-z_]\w*(?:\s*[&*])?)"
    match=re.fullmatch(pattern+r"\s*\([^()]*\)\s*(const)?(?:\s*noexcept)?",row.get("signature",""))
    if not match: return None
    args=row.get("params",[])
    if any(not re.fullmatch(pattern,a) for a in args): return None
    normalize=lambda s:re.sub(r"\s*([&*])",r"\1",s.replace("cinema::",""))
    return owner+"::"+method+"("+",".join(normalize(a) for a in args)+")"+(" const" if match[2] else "")+" -> "+normalize(match[1])

def compiler_graph(observations,signature_nodes):
    if observations is None:
        return {"status":"unavailable","types":[],"methods":[],"relationships":[],"runtime_enabled":False}
    if observations.get("evidence")!="clang_preprocessed_ast" or observations.get("runtime_enabled") is not False:
        raise ValueError("invalid compiler semantics evidence")
    types={}; declarations={}; edges=set()
    for row in observations["types"]:
        name=row["name"]
        if name in types: raise ValueError("duplicate compiler type")
        types[name]={**row,"id":key_for("compiler.type:"+name),"runtime_enabled":False}
    for row in observations["methods"]:
        owner="cinema::"+row["class"]
        if owner not in types: raise ValueError("unknown compiler receiver")
        ident=key_for("compiler.declaration:"+owner+":"+row["name"]+":"+row["signature"]+":"+row["kind"])
        sig=canonical(row)
        declarations[ident]={**row,"id":ident,"canonical_signature":sig,"runtime_enabled":False}
        edges.add((types[owner]["id"],ident,"declares"))
        if sig and key_for(sig) in signature_nodes:
            edges.add((ident,key_for(sig),"compiler_signature_match"))
    for row in types.values():
        for base in row.get("bases",[]):
            name=base.get("desugared_type","").removeprefix("class ").removeprefix("struct ")
            if name in types: edges.add((row["id"],types[name]["id"],"compiler_resolved_base"))
    return {"status":"parsed_selected_classes","types":sorted(types.values(),key=lambda x:x["id"]),
            "methods":sorted(declarations.values(),key=lambda x:x["id"]),
            "relationships":[{"from":a,"to":b,"kind":k} for a,b,k in sorted(edges)],"runtime_enabled":False}
