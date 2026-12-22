"""Observe SDK-published modeling parameter symbols and description resources.

Descriptions are the source of UI parameter type information, not command
execution contracts. Do not read installed private application resources,
resolve arbitrary IDs, or admit a command from these observations.
"""
from collections import Counter,defaultdict
from pathlib import PurePosixPath
import re
import zipfile
from research_sdk.command_inventory import MASK
from capability_registry.modeling_commands import COMMANDS,ENUM_VALUES

SYMBOL=re.compile(r"\bMDATA_[A-Z0-9_]+\b")
DECL=re.compile(r"\b(BOOL|LONG|REAL|VECTOR|STRING|FILENAME|LINK|BASELISTLINK|BUTTON|CUSTOMGUI)\s+(MDATA_[A-Z0-9_]+)\s*\{")
CONTAINER=re.compile(r"\bCONTAINER\s+([A-Za-z_][A-Za-z_0-9]*)\s*\{")
LIMIT=8*1024*1024

def scan(archive):
    headers=defaultdict(list)
    descriptions=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            parts=[p.casefold() for p in path.parts]
            if "description" not in parts or any(p in ("private","internal","impl","implementation") for p in parts):continue
            if path.suffix.lower() not in (".h",".res"):continue
            if z.getinfo(name).file_size>LIMIT:continue
            raw=z.read(name).decode("utf-8",errors="replace")
            cleaned=MASK.sub(lambda m:"".join("\n" if ch=="\n" else " " for ch in m.group()),raw)
            if path.suffix.lower()==".h":
                symbols=sorted(set(SYMBOL.findall(cleaned)))
                if symbols:headers[path.stem.casefold()].append((name,symbols))
            else:
                container=CONTAINER.search(cleaned)
                if not container or container.group(1).casefold()!=path.stem.casefold():continue
                declarations=sorted(set((symbol,kind) for kind,symbol in DECL.findall(cleaned)))
                descriptions[path.stem.casefold()].append((name,declarations))
    policies=defaultdict(set)
    for command,row in COMMANDS.items():
        for symbol,kind,lo,hi in row["settings"]:policies[symbol].add(command)
    rows=[]
    for name,entries in sorted(headers.items()):
        # No guessing when the archive has conflicting resources of the same name.
        if len(entries)!=1:continue
        header,symbols=entries[0]
        res=descriptions.get(name,[])
        kinds=defaultdict(set)
        if len(res)==1:
            for symbol,kind in res[0][1]:kinds[symbol].add(kind)
        for symbol in symbols:
            declared=next(iter(kinds[symbol])) if len(kinds[symbol])==1 else None
            rows.append({"resource":name,"header":header,"symbol":symbol,
                         "resource_type":declared,"description":res[0][0] if len(res)==1 else None,
                         "reviewed_policy_references":sorted(policies[symbol]),
                         "known_cycle_value":any(symbol in options for options in ENUM_VALUES.values()),
                         "runtime_verified":False,"evidence":"sdk_description_observation"})
    summary={"description_header_families":len({r["resource"] for r in rows}),
             "parameter_symbol_observations":len(rows),
             "with_resource_type":sum(r["resource_type"] is not None for r in rows),
             "by_resource_type":dict(Counter(r["resource_type"] or "unknown" for r in rows)),
             "referenced_by_existing_policy":sum(bool(r["reviewed_policy_references"]) for r in rows),
             "ambiguous_header_families":sum(len(v)>1 for v in headers.values()),
             "runtime_verified":False,"evidence":"sdk_resource_observations_not_headless_availability"}
    return summary,rows
