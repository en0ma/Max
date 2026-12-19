"""Lossless bounded semantic hypotheses from unpreprocessed SDK declarations.

These are lexical observations, not a C++ compiler's resolved type system.
Ownership hints never authorize allocation, release or invocation.
"""
import re

IDENT=re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
SCOPE={"namespace_definition","class_specifier","struct_specifier","union_specifier"}
def spelling(raw,node):
    return raw[node.start_byte:node.end_byte].decode("utf-8","replace")

def qualified(raw,node):
    names=[]
    while node is not None:
        if node.type in SCOPE:
            name=node.child_by_field_name("name")
            if name is None: return None
            value=spelling(raw,name)
            if not all(IDENT.fullmatch(n) for n in value.split("::")): return None
            names.append(value)
        node=node.parent
    return "::".join(reversed(names))

TYPE_NAME=re.compile(r"^(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*$")
def simple_type(raw,node):
    """Preserve a narrow exact spelling, excluding complex declarators."""
    typ=node.child_by_field_name("type")
    if typ is None: return None
    name=spelling(raw,typ).strip()
    if not TYPE_NAME.fullmatch(name): return None
    quals=[spelling(raw,x).strip() for x in node.named_children if x.type=="type_qualifier"]
    if quals not in ([],["const"]): return None
    decl=node.child_by_field_name("declarator")
    suffix=""
    if decl is not None and decl.type in ("reference_declarator","abstract_reference_declarator","pointer_declarator","abstract_pointer_declarator"):
        text=spelling(raw,decl).lstrip()
        if text.startswith("&&"): suffix="&&"
        elif text.startswith("&"): suffix="&"
        elif text.startswith("*"): suffix="*"
        else: return None
        # Reject additional indirection or cv-qualified pointer syntax.
        rest=text[len(suffix):].lstrip()
        if rest.startswith(("*","&","const","volatile")): return None
    elif decl is not None and decl.type not in ("identifier","field_identifier","function_declarator"):
        return None
    return ("const " if quals else "")+name+suffix

def semantic_records(raw,root):
    """Keep declared bases, aliases and method shapes with source locations."""
    types=[]; methods=[]
    stack=[root]
    while stack:
        node=stack.pop()
        stack.extend(reversed(node.named_children))
        if node.type in ("class_specifier","struct_specifier","union_specifier","enum_specifier"):
            name=node.child_by_field_name("name")
            if name is None: continue
            scope=qualified(raw,node if node.type in SCOPE else node.parent)
            if scope is None: continue
            if node.type=="enum_specifier": scope="::".join(filter(None,(scope,spelling(raw,name))))
            bases=next((c for c in node.named_children if c.type=="base_class_clause"),None)
            types.append({"name":scope,"kind":node.type,"line":node.start_point.row+1,
                          "bases":spelling(raw,bases).lstrip(":").strip() if bases else "",
                          "definition":node.child_by_field_name("body") is not None,
                          "syntax_uncertain":node.has_error})
        elif node.type in ("alias_declaration","type_definition"):
            name=node.child_by_field_name("name") or node.child_by_field_name("declarator")
            target=node.child_by_field_name("type")
            scope=qualified(raw,node.parent)
            if scope is None or name is None or target is None: continue
            label=spelling(raw,name)
            if not IDENT.fullmatch(label): continue
            types.append({"name":"::".join(filter(None,(scope,label))),"kind":"alias",
                          "line":node.start_point.row+1,"target":spelling(raw,target),
                          "syntax_uncertain":node.has_error})
        elif node.type=="function_declarator":
            declaration=node.parent
            # Walk declarator wrappers (pointer/reference return) but not
            # parameters or function bodies.
            while declaration is not None and declaration.type in ("pointer_declarator","reference_declarator","parenthesized_declarator"):
                declaration=declaration.parent
            if declaration is None or declaration.type not in ("field_declaration","declaration","function_definition"): continue
            name=node.child_by_field_name("declarator")
            parameters=node.child_by_field_name("parameters")
            result=declaration.child_by_field_name("type")
            scope=qualified(raw,node.parent)
            if scope is None or name is None or parameters is None or name.type not in ("identifier","field_identifier"): continue
            method=spelling(raw,name)
            if not IDENT.fullmatch(method): continue
            # Preserve spelling instead of guessing typedefs, overloads,
            # ownership or preprocessing conditions.
            prefix=raw[declaration.start_byte:name.start_byte].decode("utf-8","replace").strip()
            tail=raw[parameters.end_byte:node.end_byte].decode("utf-8","replace").strip()
            hint="unknown"
            if "*" in prefix: hint="allocation_candidate" if method in ("Alloc","Create","GetClone") else "pointer_lifetime_unknown"
            elif "&" in prefix: hint="reference_lifetime_unknown"
            elif result is not None: hint="value_or_alias_unknown"
            return_type=simple_type(raw,declaration) if result is not None else None
            parameter_types=[simple_type(raw,p) for p in parameters.named_children]
            # Canonical hypotheses only for the supported direct Cinema member
            # spelling. No namespace or typedef equivalence is inferred.
            canonical=None
            owner=scope.removeprefix("cinema::")
            if (IDENT.fullmatch(owner) and return_type and all(parameter_types) and
                tail in ("const","const noexcept") and not declaration.has_error and
                not any(x.type in ("storage_class_specifier","attribute_declaration","attribute_specifier") for x in declaration.named_children)):
                normalize=lambda t:t.replace("cinema::","")
                canonical=owner+"::"+method+"("+",".join(normalize(t) for t in parameter_types)+") const -> "+normalize(return_type)
            methods.append({"scope":scope,"name":method,"line":node.start_point.row+1,
                            "return_type":return_type,"parameter_types":parameter_types,"canonical_hypothesis":canonical,
                            "return_spelling":prefix,"parameter_spelling":spelling(raw,parameters),
                            "qualifiers":tail,"ownership_hint":hint,
                            "syntax_uncertain":declaration.has_error,"runtime_enabled":False})
    return {"types":types,"methods":methods}
