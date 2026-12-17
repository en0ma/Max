"""Private, lexical SDK resource inventory. No host access or policy admission."""
from collections import Counter
from pathlib import PurePosixPath
import re
import zipfile

from capability_registry.external import rows
from research_sdk.command_inventory import MASK
from research_sdk.modeling_descriptions import CONTAINER, LIMIT

# Only describe potential value families. A live DescID and GeData type
# check are still required, even for a resource with a familiar spelling.
CODECS={"BOOL":"bool","LONG":"int32","REAL":"real","VECTOR":"vector","COLOR":"vector",
        "STRING":"text","MATRIX":"matrix","TIME":"time","BASELISTLINK":"link","IN_EXCLUDE":"flagged_links"}
DECL=re.compile(r"\b([A-Z][A-Z0-9_]*)\s+([A-Za-z_][A-Za-z_0-9]*)\s*\{")
STRUCTURE={"CONTAINER","GROUP","CYCLE","CYCLEICONS","ACCEPT","REFUSE","DEFAULT","INCLUDE"}

def scan(archive):
    operations={r["method"]:r["id"] for r in rows() if r["method"] in
                ("description_at","parameter_get","parameter_set")}
    observations=[]
    headers=set()
    resources=set()
    skipped=0
    with zipfile.ZipFile(archive) as z:
        for entry in sorted(z.infolist(),key=lambda e:e.filename):
            path=PurePosixPath(entry.filename)
            parts={part.casefold() for part in path.parts}
            if "description" not in parts or parts & {"private","internal","impl","implementation"}:continue
            if path.suffix.lower()==".h":
                headers.add(path.with_suffix("").as_posix().casefold())
                continue
            if path.suffix.lower()!=".res":continue
            if entry.file_size>LIMIT:
                skipped+=1
                continue
            source=z.read(entry).decode("utf-8",errors="replace")
            source=MASK.sub(lambda m:"".join("\n" if c=="\n" else " " for c in m.group()),source)
            containers=CONTAINER.findall(source)
            if len(containers)!=1 or containers[0].casefold()!=path.stem.casefold():
                skipped+=1
                continue
            resources.add(path.with_suffix("").as_posix().casefold())
            line=1
            offset=0
            for match in DECL.finditer(source):
                kind,symbol=match.groups()
                if kind in STRUCTURE:continue
                line+=source.count("\n",offset,match.start())
                offset=match.start()
                gate=("review_message_contract" if kind=="BUTTON" else
                      "resolve_live_description" if kind in CODECS else "review_value_codec")
                observations.append({"resource":containers[0],"file":entry.filename,"line":line,
                    "symbol":symbol,"resource_type":kind,"candidate_codec":CODECS.get(kind),
                    "next_gate":gate,"runtime_verified":False})
    return ({"resource_files":len(resources),"headers_without_paired_resource":len(headers-resources),
             "skipped_resources":skipped,"declarations":len(observations),
             "next_gates":dict(Counter(r["next_gate"] for r in observations)),
             "runtime_coverage_measured":False},
            {"candidate_operations":operations,"declarations":observations,
             "headers_without_paired_resource":sorted(headers-resources)})
