"""Lexical SDK command/message identifier observations, not executable commands."""
from collections import Counter,defaultdict
import re
import zipfile
from pathlib import PurePosixPath

# Mask comments and literals while preserving newlines and source offsets.
MASK=re.compile(r'/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
TOKEN=re.compile(r"\b(?:MCOMMAND_|ID_MODELING_|MDATA_|MSG_|IDM_)[A-Z0-9_]+\b")
DEFINE=re.compile(r"^\s*#\s*define\s+([A-Z][A-Z0-9_]*)\b")
ENUM_ENTRY=re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*(?:=|,|$)")

def scan(archive):
    entries=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            if PurePosixPath(name).suffix.lower() not in (".h",".hpp",".hxx",".inl"):
                continue
            raw=z.read(name).decode("utf-8",errors="replace")
            cleaned=MASK.sub(lambda m:"".join("\n" if ch=="\n" else " " for ch in m.group()),raw)
            for line_no,line in enumerate(cleaned.splitlines(),1):
                # Definitions and uses are separate evidence. This scanner
                # does not evaluate macros, enum values, or conditional branches.
                define=DEFINE.match(line)
                enumerator=ENUM_ENTRY.match(line)
                for match in TOKEN.finditer(line):
                    token=match.group()
                    kind=("macro_definition" if define and token==define.group(1) and match.start()==define.start(1)
                          else "possible_enum_entry" if enumerator and token==enumerator.group(1) and match.start()==enumerator.start(1)
                          else "reference")
                    entries[token].append({"header":name,"line":line_no,"kind":kind})
    rows=[]
    for token,locations in sorted(entries.items()):
        family=token.split("_",1)[0]
        rows.append({"symbol":token,"family":family,"locations":locations,
                     "runtime_enabled":False,"required_review":"typed_payload_context_ownership_and_observation"})
    summary={"unique_identifiers":len(rows),"by_family":dict(Counter(r["family"] for r in rows)),
             "definition_candidates":sum(any(x["kind"]!="reference" for x in r["locations"]) for r in rows),
             "evidence":"lexical_observations_not_numeric_ids_or_runtime_availability"}
    return summary,rows
