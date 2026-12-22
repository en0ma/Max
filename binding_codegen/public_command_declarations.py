"""Conservative inventory of SDK-published Maxon CommandClasses declarations.

Only plain MAXON_DECLARATION(CommandClasses::EntryType, SYMBOL, "id") within
a CommandClasses namespace is considered. No private paths, implementation
registrations, generated .hxx content, inferred keys or runtime-only IDs.
This is a lexical declaration hypothesis, not proof of a headless contract.
"""
import argparse
from collections import defaultdict
from pathlib import Path,PurePosixPath
import re
import zipfile

# Preserve ordinary string literals but remove comments; skip raw strings
# rather than interpreting their contents as declarations.
LEX=re.compile(r'R"(?P<delim>[^ ()\\\t\r\n]{0,16})\([\s\S]*?\)(?P=delim)"|/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
NAMESPACE=re.compile(r'\bnamespace\s+CommandClasses\s*\{([^{}]*)\}',re.S)
DECL=re.compile(r'^\s*MAXON_DECLARATION\s*\(\s*CommandClasses\s*::\s*EntryType\s*,\s*([A-Z][A-Z0-9_]*)\s*,\s*"([a-z][a-z0-9_.-]{1,190})"\s*\)\s*;\s*$',re.M)

def source_rows(source):
    # Mask strings except the single ID literal within the accepted macro.
    # Comments and raw-string content are never scanned.
    clean=LEX.sub(lambda m:m.group() if m.group().startswith('"') else " "*len(m.group()),source)
    # Remove all quoted text from the namespace-search input so a string
    # cannot manufacture a namespace or a macro. Use matching original slices.
    masked=re.sub(r'"(?:\\.|[^"\\])*"',lambda m:" "*len(m.group()),clean)
    out=[]
    for block in NAMESPACE.finditer(masked):
        start,end=block.span(1)
        for match in DECL.finditer(clean[start:end]):
            # The macro's name must actually occur outside a string.
            a=start+match.start();b=start+match.end()
            if "MAXON_DECLARATION" not in masked[a:b]:continue
            symbol,ident=match.groups()
            if any(part in ("private","internal") for part in ident.split(".")):continue
            out.append((symbol,ident))
    return out

def discover(archive):
    by_id=defaultdict(set);by_symbol=defaultdict(set)
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path=PurePosixPath(name)
            if path.suffix.lower() not in (".h",".hpp") or not any(p.endswith(".framework") for p in path.parts):continue
            if any(p.casefold() in ("private","internal","impl","implementation") for p in path.parts):continue
            for symbol,ident in source_rows(z.read(name).decode("utf-8",errors="replace")):
                by_id[ident].add(symbol);by_symbol[symbol].add(ident)
    rows=[(next(iter(symbols)),ident) for ident,symbols in sorted(by_id.items())
          if len(symbols)==1 and len(by_symbol[next(iter(symbols))])==1]
    if len(rows)>16384:raise ValueError("public command declaration budget")
    return rows

def render(rows):
    return ("#pragma once\n#include <array>\n#include <string_view>\nnamespace omni::public_commands {\n"
        "struct Declaration { std::string_view name; std::string_view id; };\n"
        f"inline constexpr std::array<Declaration,{len(rows)}> declarations{{{{\n"
        +"".join(f'    {{"{name}","{ident}"}},\n' for name,ident in rows)+"}};\n}\n")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(render(discover(a.archive)),encoding="utf-8")

if __name__=="__main__":main()
