"""R005: inspect real SDK declarations and compile conservative candidate wrappers.
The SDK and AST stay on the runner. Public reports contain counts only.
No host invocation, ABI stability, ownership or semantic safety is inferred.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

CLASSES = {
    "BaseTime": {"Get", "GetNumerator", "GetDenominator"},
    "PointObject": {"GetPointCount"},
    "PolygonObject": {"GetPolygonCount"},
    "BaseDocument": {"GetFps", "GetBaseDrawCount"},
    "BaseObject": {"GetType"},
    "BaseDraw": set(),
    "BaseList2D": set(),
    "BaseContainer": set(),
    "GeData": set(),
    "BaseMaterial": set(),
}
SCALARS = {"Bool": "bool", "bool": "bool", "Int32": "int", "int": "int",
           "Int64": "long long", "Float": "double", "Float64": "double",
           "double": "double", "Float32": "float", "float": "float"}
def objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            break
        item, pos = decoder.raw_decode(text, pos)
        yield item

def methods(record):
    access = "private" if record.get("tagUsed") == "class" else "public"
    for child in record.get("inner", []):
        kind = child.get("kind")
        if kind == "AccessSpecDecl":
            access = child["access"]
        elif kind in ("CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl", "FunctionTemplateDecl") and not child.get("isImplicit"):
            typ = child.get("type", {}).get("qualType", "")
            parameter_types = [x.get("type", {}) for x in child.get("inner", []) if x.get("kind") == "ParmVarDecl"]
            params = [x.get("qualType", "") for x in parameter_types]
            yield {"name":child.get("name",""), "kind":kind, "access":child.get("access",access),
                   "signature":typ, "desugared_signature":child.get("type",{}).get("desugaredQualType",typ),
                   "params":params,"desugared_params":[x.get("desugaredQualType",x.get("qualType","")) for x in parameter_types],
                   "static":child.get("storageClass")=="static",
                   "deleted":bool(child.get("explicitlyDeleted")), "variadic":bool(child.get("variadic"))}

def eligible(cls, row, counts):
    if row["name"] not in CLASSES[cls]:
        return None, "not_reviewed"
    if row["kind"] != "CXXMethodDecl" or row["access"] != "public" or row["static"] or row["deleted"] or row["variadic"]:
        return None, "unsupported_method"
    if row["params"] or counts[row["name"]] != 1:
        return None, "arguments_or_overloads"
    sig = row["signature"]
    match = re.fullmatch(r"([\w:]+)\s*\(\)\s*const(?:\s+noexcept)?", sig)
    if not match:
        return None, "not_simple_const_getter"
    native = match[1].split("::")[-1]
    if native not in SCALARS:
        return None, "unsupported_return"
    return SCALARS[native], "candidate"

def wrapper(cls, method, scalar):
    return (f'extern "C" {scalar} omni_{cls}_{method}(const cinema::{cls}* self) {{\n'
            f'    return static_cast<{scalar}>(self->{method}());\n'
            '}\n')

def split_meta(item, field):
    return [x.strip().strip('"') for x in item.get(field,"").split(";") if x.strip() and not x.strip().startswith(("%(", "$("))]

def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--msbuild", required=True)
    p.add_argument("--clang", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    summary = {"evidence":"real_sdk_static_analysis", "runtime_tested":False, "classes_requested":len(CLASSES),
               "classes_parsed":0, "declarations":0, "public_declarations":0, "generated_candidates":0,
               "compiled_candidates":0, "status":"started", "rejections":{}}
    def save():
        (a.out/"sdk-compiler-report.json").write_text(json.dumps(summary, indent=2))
    save()
    try:
        project = a.project.resolve()
        cwd = project.parent
        result = run([a.msbuild,str(project),"/nologo","/p:Configuration=Release","/p:Platform=x64","/getItem:ClCompile"],cwd)
        if result.returncode:
            raise RuntimeError("MSBuild item evaluation failed")
        data = json.loads(result.stdout)
        items = data["Items"]["ClCompile"]
        item = next((x for x in items if Path(x["Identity"]).name=="main.cpp"), None)
        if not item:
            raise RuntimeError("Native main.cpp project metadata missing")
        flags = ["/nologo","/TP","/std:c++20","/MD","/EHsc"]
        for field, flag in [("AdditionalIncludeDirectories","/I"),("PreprocessorDefinitions","/D"),("ForcedIncludeFiles","/FI")]:
            flags.extend(flag+x for x in split_meta(item,field))
        flags.extend("/I"+x for x in os.environ.get("INCLUDE","").split(";") if x)
        if not split_meta(item,"AdditionalIncludeDirectories"):
            raise RuntimeError("SDK project include paths missing")
        records, wrappers, rejects = [], [], collections.Counter()
        resolved_types=[]
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"scan.cpp"
            src.write_text('#include "c4d.h"\n',encoding="utf-8")
            for cls in CLASSES:
                result=run([a.clang,*flags,"/clang:-fsyntax-only","-Xclang","-ast-dump=json","-Xclang","-ast-dump-filter","-Xclang","cinema::"+cls,str(src)],cwd)
                if result.returncode:
                    (a.out/"compiler-diagnostics.txt").write_text(result.stderr,encoding="utf-8")
                    raise RuntimeError("Clang could not parse actual SDK translation unit")
                definitions=[x for x in objects(result.stdout) if x.get("kind")=="CXXRecordDecl" and x.get("name")==cls and x.get("completeDefinition")]
                if len(definitions)!=1:
                    rejects["missing_or_ambiguous_class"]+=1
                    continue
                definition=definitions[0]
                resolved_types.append({"name":"cinema::"+cls,"kind":definition.get("tagUsed","class"),
                    "bases":[{"type":b.get("type",{}).get("qualType",""),
                              "desugared_type":b.get("type",{}).get("desugaredQualType",b.get("type",{}).get("qualType","")),
                              "access":b.get("access","unknown"),"virtual":bool(b.get("isVirtual"))} for b in definition.get("bases",[])]})
                rows=list(methods(definition))
                counts=collections.Counter(x["name"] for x in rows)
                summary["classes_parsed"]+=1
                summary["declarations"]+=len(rows)
                summary["public_declarations"]+=sum(x["access"]=="public" for x in rows)
                for row in rows:
                    scalar,reason=eligible(cls,row,counts)
                    row.update({"class":cls,"classification":reason})
                    records.append(row)
                    if scalar:
                        wrappers.append(wrapper(cls,row["name"],scalar))
                    else:
                        rejects[reason]+=1
            # Only publish resolved observations after the selected real SDK
            # translation units have parsed successfully. Wrapper compilation
            # is a separate evidence level.
            semantic={"evidence":"clang_preprocessed_ast","runtime_enabled":False,
                      "types":resolved_types,"methods":records}
            raw=json.dumps(semantic,indent=2).encode("utf-8")
            (a.out/"compiler-semantics.private.json").write_bytes(raw)
            summary["semantic_sha256"]=hashlib.sha256(raw).hexdigest()
            summary["semantic_status"]="parsed_selected_classes"
            summary["rejections"]=dict(rejects)
            summary["generated_candidates"]=len(wrappers)
            (a.out/"sdk-inventory.private.json").write_text(json.dumps(records,indent=2))
            generated=a.out/"generated.private.cpp"
            generated.write_text('#include "c4d.h"\n\n'+"\n".join(wrappers),encoding="utf-8")
            save()
            if not wrappers:
                raise RuntimeError("No eligible bindings discovered")
            compiled=run([a.clang,*flags,"/c",str(generated.resolve()),"/Fo"+str(Path(tmp)/"generated.obj")],cwd)
            if compiled.returncode or not (Path(tmp)/"generated.obj").exists():
                (a.out/"compiler-diagnostics.txt").write_text(compiled.stderr,encoding="utf-8")
                raise RuntimeError("Generated wrapper compilation failed")
            summary["compiled_candidates"]=len(wrappers)
            summary["status"]="compiled_object_only"
    except Exception as exc:
        summary["status"]="failed"
        summary["failure"]=str(exc)
        raise
    finally:
        save()
        print(json.dumps(summary,indent=2))

if __name__=="__main__":
    main()
