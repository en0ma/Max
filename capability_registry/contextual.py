"""Reviewed contextual C++ SDK signatures; canonical identity, not feature commands.

These routes are opt-in acceptance candidates, never production authorization.
The native owner independently resolves receivers, validates codecs and checks
mutations. This module is the source for the compiled signature policy table.
"""
from capability_registry.registry import key_for

SPECS = [
  {
    "method": "get_time",
    "signature": "BaseDocument::GetTime() const -> const BaseTime&",
    "receiver": "document",
    "effect": "read",
    "args": [],
    "result": "seconds"
  },
  {
    "method": "set_time",
    "signature": "BaseDocument::SetTime(const BaseTime&) -> void",
    "receiver": "document",
    "effect": "write",
    "args": [
      "seconds"
    ],
    "result": "void"
  },
  {
    "method": "execute_passes",
    "signature": "BaseDocument::ExecutePasses(BaseThread*,Bool,Bool,Bool,BUILDFLAGS) -> Bool",
    "receiver": "document",
    "effect": "write",
    "args": [
      "null",
      "bool",
      "bool",
      "bool",
      "none_flags"
    ],
    "result": "bool"
  },
  {
    "method": "get_cache",
    "signature": "BaseObject::GetCache() const -> const BaseObject*",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "get_deform_cache",
    "signature": "BaseObject::GetDeformCache() const -> const BaseObject*",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "get_type",
    "signature": "C4DAtom::GetType() const -> Int32",
    "receiver": "object_or_lease",
    "effect": "read",
    "args": [],
    "result": "int32"
  }
, {"method":"alloc_object","signature":"BaseObject::Alloc(Int32) static -> BaseObject*","receiver":"document","effect":"write","args":["int32"],"result":"resource"},
{"method":"get_first_object","signature":"BaseDocument::GetFirstObject() const -> BaseObject*","receiver":"document","effect":"read","args":[],"result":"resource"},
{"method":"insert_object","signature":"BaseDocument::InsertObject(BaseObject*,BaseObject*,BaseObject*,Bool,Bool) -> void","receiver":"document","effect":"write","args":["owned_object","object_ref","null","bool","bool"],"result":"resource"},
{"method":"alloc_mesh","signature":"PolygonObject::Alloc(Int32,Int32) static -> PolygonObject*","receiver":"document","effect":"write","args":["int32","int32"],"result":"resource"},
{"method":"alloc_spline","signature":"SplineObject::Alloc(Int32,SPLINETYPE) static -> SplineObject*","receiver":"document","effect":"write","args":["int32","linear"],"result":"resource"},
{"method":"alloc_material","signature":"BaseMaterial::Alloc(Int32) static -> BaseMaterial*","receiver":"document","effect":"write","args":["int32"],"result":"resource"},
{"method":"insert_material","signature":"BaseDocument::InsertMaterial(BaseMaterial*,BaseMaterial*,Bool) -> void","receiver":"document","effect":"write","args":["owned_material","null","false"],"result":"material_resource"}
]
def rows():
    return [{"id":key_for(s["signature"]),"name":s["signature"],"signature":s["signature"],
             "receiver":s["receiver"],"effect":s["effect"],"arguments":s["args"],"result_type":s["result"],
             "runtime_enabled":False,"execution_strategy":"generated_cpp",
             "acceptance_only":True,"contextual":True} for s in SPECS]

def generated_header():
    result="#pragma once\n// Generated from capability_registry/contextual.py. Never admit arbitrary signatures.\n#include <string_view>\nnamespace omni::contextual {\nenum class Method { "
    result+=", ".join(s["method"] for s in SPECS)+" };\nstruct Policy { std::string_view id; Method method; bool write; };\ninline constexpr Policy policies[]={\n"
    for s in SPECS:
        result+='    {"'+key_for(s["signature"])+'",Method::'+s["method"]+','+str(s["effect"]=="write").lower()+'},\n'
    return result+"};\ninline const Policy* find(std::string_view id) {for(const auto& p:policies)if(p.id==id)return &p;return nullptr;}\n}\n"
