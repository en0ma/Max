"""SDK-wide syntax discovery, independent of native toolchain or license.
This is an unpreprocessed syntax index, never an invocation allowlist.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
from tree_sitter import Language, Parser
import tree_sitter_cpp
try:
    from research_sdk.semantics import semantic_records
except ModuleNotFoundError:  # direct CLI execution from research_sdk/
    from semantics import semantic_records

HEADER_EXT = {".h", ".hpp", ".hxx", ".inl"}
KINDS = {"class_specifier", "struct_specifier", "union_specifier", "enum_specifier",
         "function_declarator", "function_definition", "template_declaration",
         "type_definition", "alias_declaration", "namespace_definition"}
def framework(name):
    return next((p for p in PurePosixPath(name).parts if p.endswith(".framework")), "(outside frameworks)")

def inventory(archive):
    parser = Parser(Language(tree_sitter_cpp.language()))
    records = []
    totals = collections.Counter()
    groups = collections.defaultdict(collections.Counter)
    with zipfile.ZipFile(archive) as z:
        headers = sorted(n for n in z.namelist() if PurePosixPath(n).suffix.lower() in HEADER_EXT and not n.endswith("/"))
        names = collections.defaultdict(list)
        for n in headers:
            names[PurePosixPath(n).name].append(n)
        for name in headers:
            source = z.read(name)
            root = parser.parse(source).root_node
            group = groups[framework(name)]
            for c in (totals, group):
                c["headers"] += 1
                c["headers_with_parse_errors"] += int(root.has_error)
                c["bytes"] += len(source)
            stack = [root]
            symbols, includes = [], []
            while stack:
                node = stack.pop()
                if node.type in KINDS:
                    child = node.child_by_field_name("name") or node.child_by_field_name("declarator")
                    if child:
                        label = source[child.start_byte:child.end_byte].decode("utf-8","replace")
                        # Declarators can contain argument lists. Keep raw names only in private index.
                        symbols.append({"kind":node.type,"label":label,"line":node.start_point.row+1,
                                        "subtree_has_error":node.has_error})
                    for c in (totals,group):
                        c[node.type] += 1
                elif node.type == "preproc_include":
                    child = node.child_by_field_name("path")
                    if child:
                        target = source[child.start_byte:child.end_byte].decode("utf-8","replace")
                        plain = target[1:-1] if target.startswith(('"','<')) and target.endswith(('"','>')) else ""
                        matches = [n for n in names.get(PurePosixPath(plain).name,[]) if n==plain or n.endswith("/"+plain)] if plain else []
                        status = "unique_suffix" if len(matches)==1 else "ambiguous" if matches else "unresolved"
                        includes.append({"target":target,"resolution":status,"candidates":matches})
                        for c in (totals,group):
                            c["includes_"+status] += 1
                elif node.type == "ERROR" or node.is_missing:
                    for c in (totals,group):
                        c["error_or_missing_nodes"] += 1
                stack.extend(reversed(node.children))
            semantics=semantic_records(source,root)
            for c in (totals,group):
                c["semantic_type_observations"]+=len(semantics["types"])
                c["semantic_method_observations"]+=len(semantics["methods"])
            records.append({"header":name,"sha256":hashlib.sha256(source).hexdigest(),
                            "parse_has_error":root.has_error,"symbols":symbols,"includes":includes,"semantics":semantics})
    report={"evidence":"real_sdk_unpreprocessed_syntax_index","runtime_tested":False,
            "compiler_verified":False,"counts":dict(totals),
            "frameworks":{k:dict(v) for k,v in sorted(groups.items())}}
    return report, records

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    report,records=inventory(args.archive)
    with args.archive.open("rb") as f:
        report["archive_sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
    (args.out/"syntax-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (args.out/"syntax-index.private.json").write_text(json.dumps(records),encoding="utf-8")
    print(json.dumps({"evidence":report["evidence"],"counts":report["counts"]},indent=2))
    if not report["counts"].get("headers"):
        raise SystemExit("No SDK headers discovered")
if __name__=="__main__":
    main()
