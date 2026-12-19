import unittest
from dataclasses import replace
from capability_registry.linker import Linker,Route,Context,summarize

CAP="ob:"+"a"*32
SDK="b"*64
BIN="c"*64
INV={"capabilities":[{"id":CAP,"best_evidence":"linked_export","runtime_enabled":True}]}
CTX=Context(SDK,"2027.0",BIN,"session",frozenset({"document"}),
            frozenset({"capability:"+CAP,"effect:read","scene.read"}),True)
R=Route(CAP,"native","generated_cpp","read",SDK,"2027.0",BIN,"fixture-test","fixture-review",
        frozenset({"document"}),frozenset({"scene.read"}),True,True)
class LinkerTests(unittest.TestCase):
    def test_inventory_cannot_authorize(self):
        self.assertEqual(Linker(INV).resolve(CAP,CTX).status,"no_verified_route")
        self.assertEqual(summarize(INV)["authorized_routes"],0)
    def test_exact_route(self):
        self.assertEqual(Linker(INV,[R]).resolve(CAP,CTX).route_id,"native")
    def test_unverified(self):
        d=Linker(INV,[replace(R,runtime_verified=False)]).resolve(CAP,CTX)
        self.assertEqual(d.rejected,(("native","missing_runtime_review"),))
    def test_wrong_binary(self):
        d=Linker(INV,[R]).resolve(CAP,replace(CTX,binary_hash="d"*64))
        self.assertEqual(d.rejected[0][1],"host_identity_mismatch")
    def test_permission(self):
        self.assertEqual(Linker(INV,[R]).resolve(CAP,replace(CTX,permissions=frozenset())).rejected[0][1],"permission_denied")
    def test_context(self):
        self.assertEqual(Linker(INV,[R]).resolve(CAP,replace(CTX,available_context=frozenset())).rejected[0][1],"missing_context")
    def test_thread(self):
        self.assertEqual(Linker(INV,[R]).resolve(CAP,replace(CTX,owner_thread=False)).status,"invalid_host_context")
    def test_effect(self):
        self.assertEqual(Linker(INV,[R]).resolve(CAP,CTX,"write").rejected[0][1],"effect_mismatch")
    def test_alternative_requires_review(self):
        alt=replace(R,route_id="reflect",strategy="reflection")
        self.assertEqual(Linker(INV,[alt]).resolve(CAP,CTX).rejected[0][1],"missing_equivalence_review")
        self.assertEqual(Linker(INV,[replace(alt,equivalence_review="fixture-equivalence")]).resolve(CAP,CTX).route_id,"reflect")
    def test_deterministic(self):
        alt=replace(R,route_id="reflect",strategy="reflection",equivalence_review="fixture-equivalence")
        for routes in ([R,alt],[alt,R]):
            self.assertEqual(Linker(INV,routes).resolve(CAP,CTX).route_id,"native")
        self.assertEqual(Linker(INV,[R,alt]).resolve(CAP,CTX,allowed_strategies=("reflection",)).route_id,"reflect")
    def test_unknown_and_duplicate(self):
        self.assertEqual(Linker(INV).resolve("missing",CTX).status,"unknown_capability")
        with self.assertRaises(ValueError): Linker(INV,[R,R])
    def test_acceptance_routes_cannot_escape_lab(self):
        lab=replace(R,enabled=False,runtime_verified=False,verification_id="",acceptance_only=True)
        ctx=replace(CTX,available_context=CTX.available_context|{"isolated_scene_lab"})
        self.assertEqual(Linker(INV,[lab]).resolve(CAP,ctx).status,"no_verified_route")
        self.assertEqual(Linker(INV,[lab],acceptance_mode=True).resolve(CAP,CTX).status,"no_verified_route")
        self.assertEqual(Linker(INV,[lab],acceptance_mode=True).resolve(CAP,ctx).status,"resolved")
        self.assertEqual(Linker(INV,[replace(lab,enabled=True)],acceptance_mode=True).resolve(CAP,ctx).status,"no_verified_route")
        self.assertEqual(Linker(INV,[lab],acceptance_mode=True).resolve(CAP,replace(ctx,binary_hash="d"*64)).status,"no_verified_route")
    def test_missing_review(self):
        self.assertEqual(Linker(INV,[replace(R,review_id="")]).resolve(CAP,CTX).status,"no_verified_route")
if __name__=="__main__":
    unittest.main()
