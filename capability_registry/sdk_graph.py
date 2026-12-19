"""Aggregate private lexical SDK observations into an explicit graph."""
import re
from capability_registry.registry import key_for

NAME=re.compile(r"^(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*$")
def build_sdk_graph(records):
    types={}; methods=[]; edges=[]
    for record in records:
        semantics=record.get("semantics",{})
        for row in semantics.get("types",[]):
            name=row["name"]
            ident=key_for("sdk.type:"+name)
            node=types.setdefault(name,{"id":ident,"name":name,"observations":[],"runtime_enabled":False})
            node["observations"].append({**row,"header":record["header"],"header_sha256":record["sha256"]})
        for row in semantics.get("methods",[]):
            # A source observation ID distinguishes overloads and conditional
            # declarations without pretending they are canonical ABI signatures.
            ident=key_for("sdk.declaration:"+record["header"]+":"+str(row["line"])+":"+row["scope"]+":"+row["name"]+":"+row["return_spelling"]+row["parameter_spelling"]+row["qualifiers"])
            methods.append({**row,"id":ident,"header":record["header"],"header_sha256":record["sha256"],"runtime_enabled":False})
    def resolve(name,scope):
        if not NAME.fullmatch(name): return None
        if name.startswith("::"): return types.get(name[2:])
        parts=scope.split("::") if scope else []
        for n in range(len(parts),-1,-1):
            candidate="::".join(parts[:n]+[name])
            if candidate in types: return types[candidate]
        return None
    for node in types.values():
        scope=node["name"].rpartition("::")[0]
        for observation in node["observations"]:
            candidates=[("declared_base",re.sub(r"\b(?:public|protected|private|virtual)\b","",x).strip()) for x in observation.get("bases","").split(",") if x.strip()]
            if observation.get("target"): candidates.append(("declared_alias",observation["target"]))
            for kind,name in candidates:
                target=resolve(name,scope)
                if target is not None:
                    edges.append((node["id"],target["id"],kind))
    for method in methods:
        owner=types.get(method["scope"])
        if owner is not None: edges.append((owner["id"],method["id"],"declares"))
        for kind,spelling in [("returns",method.get("return_type"))]+[("parameter_type",x) for x in method.get("parameter_types",[])]:
            if not spelling: continue
            name=spelling.removeprefix("const ").rstrip("*&")
            target=resolve(name,method["scope"])
            if target is not None: edges.append((method["id"],target["id"],kind))
    unique={m["id"]:m for m in methods}
    return {"evidence":"unpreprocessed_lexical_semantics","runtime_enabled":False,
            "types":sorted(types.values(),key=lambda x:x["id"]),
            "declarations":sorted(unique.values(),key=lambda x:x["id"]),
            "relationships":[{"from":a,"to":b,"kind":k} for a,b,k in sorted(set(edges))]}
