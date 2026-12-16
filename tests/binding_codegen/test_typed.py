import unittest
from pathlib import Path
from binding_codegen.typed import CONTRACTS, generate, proposed, scene_header, scene_bindings, scene_setters, scalar_parameter_header, transaction_policy_header

class TypedTests(unittest.TestCase):
    def test_generated_scene_header_matches_compiler(self):
        header=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_scene_bindings.h"
        self.assertEqual(header.read_text(encoding="utf-8"),scene_header())
    def test_owned_factories_are_generated(self):
        from binding_codegen.typed import ownership_bindings
        from capability_registry.scene_catalog import RESOURCE_FACTORIES
        source=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_persistent_scene.h"
        text=source.read_text(encoding="utf-8")
        generated=ownership_bindings()
        for row in RESOURCE_FACTORIES.values():
            self.assertIn("allocate_"+row["name"],generated)
            self.assertIn("ob_owned::allocate_"+row["name"],text)
        self.assertIn("std::is_same_v",generated)
        self.assertEqual(text.count("transfer_to_host(owned"),3)
        self.assertNotIn("owned.release()",text)

    def test_runtime_parameter_selector_uses_dynamic_description(self):
        source=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_persistent_scene.h"
        text=source.read_text(encoding="utf-8")
        self.assertIn("reviewed_description(object,p.path,p.depth",text)
        self.assertIn("reviewed_description(object,description.path,description.depth",text)
        self.assertNotIn("DescID::Create(DescLevel(p.id))",text)
        self.assertIn("DescID::Create(DescLevel(PRIM_SPHERE_RAD,DTYPE_REAL,0))",text)
        self.assertNotIn("const DescID parameter(DescLevel(",text)
        self.assertNotIn("ConstDescID(DescLevel(p.id))",text)
        self.assertIn("reviewed_vector_components(object,parameter,components)",text)
        adapter=source.with_name("omni_cinema_parameters.h").read_text(encoding="utf-8")
        self.assertIn("CheckDescID(requested,objects,&complete)",adapter)
        self.assertIn("complete.GetDepth()!=2",adapter)
    def test_transaction_policy_matches_genome(self):
        from capability_registry.scene_catalog import TRANSACTION_WRITES, TRANSACTION_READS
        header=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_transaction_policy.h"
        self.assertEqual(header.read_text(encoding="utf-8"),transaction_policy_header())
        self.assertEqual(TRANSACTION_WRITES,{4,5,7,12,14,16,17,19,20,21,23,26,27,29,31,49,50,51})
        self.assertFalse(TRANSACTION_WRITES&TRANSACTION_READS)
        self.assertFalse({10,36}&(TRANSACTION_WRITES|TRANSACTION_READS))
    def test_scalar_parameter_header_matches_genome(self):
        header=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_scalar_parameters.h"
        self.assertEqual(header.read_text(encoding="utf-8"),scalar_parameter_header())
    def test_compiler_contracts_derive_from_genome(self):
        from capability_registry.scene_catalog import reviewed_getter_contracts
        self.assertEqual(CONTRACTS,reviewed_getter_contracts())
        self.assertEqual(set(CONTRACTS),set(c for _,c in scene_bindings())|
                         set(c for _,c in __import__("binding_codegen.typed",fromlist=["scene_scalar_bindings"]).scene_scalar_bindings())|
                         set(c for _,c in __import__("binding_codegen.typed",fromlist=["scene_numeric_bindings"]).scene_numeric_bindings()))

    def test_scene_bindings_are_canonical_reviewed_signatures(self):
        from capability_registry.scene_catalog import contracts
        from capability_registry.registry import signature, key_for
        rows={r["opcode"]:r for r in contracts()}
        routes=dict(scene_bindings())
        self.assertEqual(set(routes),{5,6,11,12,13,14,15})
        for op,c in routes.items():
            sig=signature(c[0],c[1],c[2],c[4])
            self.assertEqual(rows[op]["native_readback_signature"],sig)
            self.assertEqual(rows[op]["related_signature_id"],key_for(sig))
    def test_scene_numeric_bindings_are_canonical(self):
        from binding_codegen.typed import scene_numeric_bindings
        from capability_registry.scene_catalog import contracts
        from capability_registry.registry import signature, key_for
        rows={r["opcode"]:r for r in contracts()}
        compiled=dict(scene_numeric_bindings())
        self.assertEqual(set(compiled),{39,40,41,42,43,44})
        for op,c in compiled.items():
            self.assertIn(c[3],("mat12","f64","i32"))
            self.assertEqual(rows[op]["id"],key_for(signature(c[0],c[1],c[2],c[4])))
            self.assertIn("omni_"+c[0]+"_"+c[1],scene_header())

    def test_reference_return_is_exact_and_copied_to_wire(self):
        from capability_registry.registry import signature
        c=next(c for c in CONTRACTS if c[1]=="GetMl")
        self.assertEqual(signature(c[0],c[1],c[2],c[4]),"BaseObject::GetMl() const -> const Matrix&")
        _,code=generate(c)
        self.assertIn("using Ret = const cinema::Matrix&;",code)
        self.assertIn("Ret value = (obj->*native_method)();",code)
        self.assertIn("out[11]",code)

    def test_resource_bindings_are_canonical(self):
        from binding_codegen.typed import scene_resource_bindings
        from capability_registry.scene_catalog import contracts
        from capability_registry.registry import signature, key_for
        rows={r["opcode"]:r for r in contracts()}
        routes=dict(scene_resource_bindings())
        self.assertEqual(set(routes),{45,46,47})
        for op,c in routes.items():
            self.assertEqual(rows[op]["id"],key_for(signature(c[0],c[1],c[2],c[4])))
            self.assertIn("static_cast<ResourceGetter>(&cinema::BaseObject::"+c[1]+")",scene_header())
            self.assertIn('case '+str(op)+': return "'+signature(c[0],c[1],c[2],c[4])+'";',scene_header())
            self.assertIn("omni::native_call::BorrowedBinding<",scene_header())

    def test_scene_scalar_bindings_are_canonical(self):
        from binding_codegen.typed import scene_scalar_bindings
        from capability_registry.scene_catalog import contracts
        from capability_registry.registry import signature, key_for
        rows={r["opcode"]:r for r in contracts()}
        compiled=dict(scene_scalar_bindings())
        self.assertEqual(set(compiled),{25,37,38})
        for op,c in compiled.items():
            self.assertEqual(c[2:4],("Int32","i32"))
            self.assertEqual(rows[op]["id"],key_for(signature(c[0],c[1],c[2],c[4])))
            self.assertIn("omni_"+c[0]+"_"+c[1],scene_header())

    def test_scene_setters_are_exact_reviewed_signatures(self):
        from capability_registry.scene_catalog import contracts, setter_signature
        from capability_registry.registry import key_for
        rows={r["opcode"]:r for r in contracts()}
        routes=dict(scene_setters())
        self.assertEqual(routes,{5:"SetRelPos",12:"SetRelRot",14:"SetRelScale"})
        for op,method in routes.items():
            sig=setter_signature(method)
            self.assertEqual(rows[op]["native_setter_signature"],sig)
            self.assertEqual(rows[op]["native_setter_signature_id"],key_for(sig))
            self.assertIn("static_cast<Setter>(&cinema::BaseObject::"+method+")",scene_header())
            self.assertIn('case '+str(op)+': return "'+sig+'";',scene_header())
            self.assertIn('{"'+sig+'", &omni::native_call::WriteBinding<',scene_header())
    def test_vec3(self):
        c=next(c for c in CONTRACTS if c[1]=="GetRelPos")
        symbol,code=generate(c)
        self.assertEqual(symbol,"omni_BaseObject_GetRelPos")
        self.assertIn("capacity < 3",code)
        self.assertIn("out[2]",code)
    def test_matrix(self):
        c=next(c for c in CONTRACTS if c[1]=="GetMg")
        _,code=generate(c)
        self.assertIn("capacity < 12",code)
        self.assertIn("value.sqmat.v3.z",code)
    def test_args(self):
        c=next(c for c in CONTRACTS if c[1]=="GetInt32")
        _,code=generate(c)
        self.assertIn("cinema::Int32, cinema::Int32",code)
        self.assertIn("a1",code)
    def test_reject(self):
        with self.assertRaises(ValueError):
            generate(("BaseObject","SetMg","void","f64",()))
    def test_bare_and_qualified_declarator_candidates(self):
        rows=[{"header":"cinema.framework/a.h","symbols":[{"kind":"function_declarator","label":s} for s in ("GetRelPos","BaseObject::GetAbsPos() const","NotGetMg","GetInt32Other","unrelated GetFloat()")]}]
        self.assertEqual({c[1] for c in proposed(rows)},{"GetRelPos","GetAbsPos"})
    def test_proposal(self):
        rows=[{"header":"cinema.framework/a.h","symbols":[{"kind":"function_declarator","label":"GetMg() const"}]}]
        self.assertEqual([c[1] for c in proposed(rows)],["GetMg"])
if __name__=="__main__":
    unittest.main()
