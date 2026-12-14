"""Build a conservative header dependency index from R005.2 syntax evidence.

Edges mean a unique archive suffix match for an unpreprocessed #include.
They do not mean compiler-resolved includes, class dependencies, or capabilities.
The graph ranks research targets, never grants runtime execution permissions.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath

def framework(name):
    return next((p for p in PurePosixPath(name).parts if p.endswith(".framework")), "(outside frameworks)")

def reachable(graph, start):
    seen={start}
    todo=[start]
    while todo:
        for nxt in graph[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    seen.remove(start)
    return seen

def index(records):
    by_name={}
    for row in records:
        name=row["header"]
        if name in by_name:
            raise ValueError("duplicate header identity")
        by_name[name]=row
    graph={name:set() for name in by_name}
    reverse={name:set() for name in by_name}
    status=Counter()
    for name,row in by_name.items():
        for inc in row["includes"]:
            candidates=inc["candidates"]
            if inc["resolution"]!="unique_suffix":
                status[inc["resolution"]]+=1
                continue
            if len(candidates)!=1 or candidates[0] not in graph:
                raise ValueError("inconsistent unique include resolution")
            target=candidates[0]
            status["unique_suffix"]+=1
            graph[name].add(target)
            reverse[target].add(name)
    framework_edges=Counter()
    for name,targets in graph.items():
        for target in targets:
            framework_edges[(framework(name),framework(target))]+=1
    rankings=[]
    unassigned=set(graph)
    components=[]
    for name in sorted(graph):
        upstream=reachable(reverse,name)
        downstream=reachable(graph,name)
        if name in unassigned:
            component=sorted({name}|(upstream&downstream))
            components.append(component)
            unassigned.difference_update(component)
        row=by_name[name]
        rankings.append({"header":name,"framework":framework(name),
                         "direct_dependents":len(reverse[name]-{name}),
                         "transitive_dependents":len(upstream),
                         "direct_dependencies":len(graph[name]-{name}),
                         "transitive_dependencies":len(downstream),
                         "dependent_frameworks":len({framework(n) for n in upstream}-{framework(name)}),
                         "syntax_has_error":bool(row.get("parse_has_error")),
                         "declaration_nodes":len(row.get("symbols",[]))})
    rankings.sort(key=lambda r:(-r["transitive_dependents"],-r["direct_dependents"],r["header"]))
    cycles=[c for c in components if len(c)>1 or c[0] in graph[c[0]]]
    report={"evidence":"real_sdk_candidate_include_graph","compiler_resolved":False,"runtime_tested":False,
            "headers":len(graph),"unique_edges":sum(map(len,graph.values())),
            "include_occurrences":dict(status),"cyclic_components":len(cycles),
            "headers_in_cycles":sum(map(len,cycles)),
            "largest_component":max(map(len,components),default=0),
            "cross_framework_edges":sum(n for (a,b),n in framework_edges.items() if a!=b),
            "framework_edges":[{"including":a,"included":b,"edges":n} for (a,b),n in sorted(framework_edges.items())],
            "max_transitive_dependents":max((r["transitive_dependents"] for r in rankings),default=0),
            "ranking_basis":"distinct transitive reverse include reach, then direct reverse reach; not feature coverage"}
    private={"rankings":rankings,"cycles":cycles,"edges":{k:sorted(v) for k,v in sorted(graph.items())}}
    return report,private

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--index",required=True,type=Path)
    p.add_argument("--syntax-report",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    raw=a.index.read_bytes()
    syntax=json.loads(a.syntax_report.read_text(encoding="utf-8"))
    records=json.loads(raw)
    report,private=index(records)
    if report["headers"]!=syntax["counts"]["headers"]:
        raise ValueError("syntax report/index mismatch")
    report["archive_sha256"]=syntax["archive_sha256"]
    report["index_sha256"]=hashlib.sha256(raw).hexdigest()
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"dependency-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (a.out/"dependency-index.private.json").write_text(json.dumps(private),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="framework_edges"},indent=2))

if __name__=="__main__":
    main()
