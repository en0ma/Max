"""Compile a dynamic native graph plan from a reviewed local vocabulary.

A node token selects an exact locally reviewed root-level instance ID, path
and asset. Port paths and allowed connections are local policy, not guessed
SDK strings. The result is an exact topology delta compiled before mutation.
"""
from host.cinema4d.external_editor import Rejected

def compile_plan(rule,before,steps):
    if type(steps) is not list or not 1<=len(steps)<=32:
        raise Rejected("graph plan budget")
    vocabulary=rule.get("dynamic_nodes")
    connections=rule.get("dynamic_edges")
    if type(vocabulary) is not dict or not vocabulary or len(vocabulary)>512 or type(connections) not in (list,tuple) or len(connections)>4096:
        raise Rejected("no reviewed dynamic graph vocabulary")
    nodes={path:asset for path,asset in before["nodes"]}
    edges={tuple(pair) for pair in before["edges"]}
    if len(nodes)!=len(before["nodes"]) or len(edges)!=len(before["edges"]):
        raise Rejected("ambiguous graph state")
    paths=set();ids=set();ports={}
    for token,row in vocabulary.items():
        if (type(token) is not str or type(row) is not dict or set(row)!={"id","path","asset","ports","removable"} or
            any(type(row[k]) is not str or not row[k] for k in ("id","path","asset")) or row["path"] in paths or row["id"] in ids or
            type(row["removable"]) is not bool or type(row["ports"]) is not dict or len(row["ports"])>128):
            raise Rejected("invalid local graph vocabulary")
        paths.add(row["path"]);ids.add(row["id"])
        for path,direction in row["ports"].items():
            if type(path) is not str or not path or path in ports or direction not in ("input","output"):
                raise Rejected("invalid local graph port")
            ports[path]=(row["path"],row["asset"],direction)
    permitted=set()
    for edge in connections:
        if type(edge) not in (tuple,list) or len(edge)!=2 or any(type(v) is not str for v in edge):
            raise Rejected("invalid local graph edge")
        src,dst=edge
        if src not in ports or dst not in ports or ports[src][2]!="output" or ports[dst][2]!="input":
            raise Rejected("invalid local graph edge direction")
        permitted.add((src,dst))
    compiled=[]
    for step in steps:
        if type(step) is not dict:raise Rejected("invalid graph step")
        op=step.get("op")
        if op in ("add","remove"):
            if set(step)!={"op","node"}:raise Rejected("invalid graph node step")
            if type(step["node"]) is not str:raise Rejected("invalid graph node token")
            row=vocabulary.get(step["node"])
            if row is None:raise Rejected("unreviewed graph node")
            path=row["path"]
            if op=="add":
                if path in nodes:raise Rejected("graph node already present")
                nodes[path]=row["asset"]
                compiled.append({"op":"add","id":row["id"],"asset":row["asset"]})
            else:
                if not row["removable"] or nodes.get(path)!=row["asset"]:
                    raise Rejected("unreviewed graph removal")
                # Every incident port must be disconnected before removal.
                # Unknown implicit side effects are caught by exact readback.
                if any(a in row["ports"] or b in row["ports"] for a,b in edges):
                    raise Rejected("connected graph node cannot be removed")
                del nodes[path];compiled.append({"op":"remove","path":path})
        elif op in ("connect","replace_input","disconnect"):
            if set(step)!={"op","source","target"} or any(type(step[k]) is not str for k in ("source","target")):
                raise Rejected("invalid graph connection step")
            pair=(step["source"],step["target"])
            if pair not in permitted:raise Rejected("unreviewed graph connection")
            if op!="disconnect" and pair in edges:raise Rejected("duplicate graph connection")
            for endpoint in pair:
                path,asset,_=ports[endpoint]
                if nodes.get(path)!=asset:raise Rejected("graph endpoint absent or wrong asset")
            incoming={e for e in edges if e[1]==pair[1]}
            if op=="disconnect":
                # The SDK removes input wires as a group. Only admit an
                # exact single incoming edge so no foreign wire is removed.
                if incoming!={pair}:raise Rejected("disconnect requires one exact reviewed input edge")
                edges.remove(pair);compiled.append(dict(step));continue
            if incoming:
                if op!="replace_input" or not incoming<=permitted:
                    raise Rejected("unreviewed existing input connection")
                edges-=incoming
            edges.add(pair);compiled.append(dict(step))
        else:raise Rejected("unsupported graph plan step")
    if len(nodes)>4096 or len(edges)>16384:raise Rejected("graph topology budget")
    return {"before":before,"after":{"nodes":sorted([p,a] for p,a in nodes.items()),
            "edges":sorted([a,b] for a,b in edges)},"steps":compiled}
