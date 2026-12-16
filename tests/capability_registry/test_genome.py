import unittest
from capability_registry.genome import build_genome, generated_routes
from capability_registry.registry import key_for, signature
from capability_registry.scene_catalog import contracts

class GenomeTests(unittest.TestCase):
    def test_join_preserves_research_and_review_boundaries(self):
        rows=contracts()
        generated=generated_routes(rows)
        self.assertEqual({r["opcode"] for r in generated.values()},{5,6,11,12,13,14,15,25,37,38,39,40,41,42,43,44,45,46,47})
        sig=signature("BaseObject","GetRelPos","Vector",())
        unrelated=signature("BaseTime","GetNumerator","Int32",())
        research={"sdk_archive_sha256":"a"*64,"capabilities":[
            {"id":key_for(s),"signature":s,"best_evidence":"linked_export","runtime_enabled":False}
            for s in (sig,unrelated)]}
        graph=build_genome(research,rows)
        nodes={n["id"]:n for n in graph["signature_nodes"]}
        self.assertEqual(nodes[key_for(sig)]["research_observation"],research["capabilities"][0])
        self.assertEqual(len(nodes[key_for(sig)]["semantic_relationships"]),2)
        self.assertEqual(nodes[key_for(sig)]["acceptance_capability"],key_for(sig))
        self.assertIsNone(nodes[key_for(unrelated)]["acceptance_capability"])
        self.assertTrue(all(n["runtime_enabled"] is False for n in nodes.values()))
        self.assertFalse(graph["runtime_enabled"])
        self.assertEqual(graph["schema_version"],2)
        self.assertEqual({p["name"] for p in graph["parameter_nodes"]},
                         {"cube.dimensions","cube.fillet","sphere.radius","sphere.segments","camera.focal_length","light.intensity_permille","bend.strength_mrad","extrude.offset"})
        known={n["id"] for n in graph["signature_nodes"]+graph["parameter_nodes"]+graph["semantic_contracts"]+graph["compositions"]}
        self.assertTrue(all(e["from"] in known and e["to"] in known for e in graph["relationships"]))
        self.assertEqual(next(r for r in rows if r["name"]=="create_object")["resource_policy"]["action"],"allocate_insert")
        for row in generated.values():
            self.assertNotEqual(row["id"],key_for("scene.lab.v1:"+row["name"]))
    def test_unified_catalog_distinct_contracts_and_no_authority(self):
        graph=build_genome({"capabilities":[]},contracts())
        rows=graph["operational_inventory"]["capabilities"]
        self.assertEqual(len(rows),len({r["id"] for r in rows}))
        self.assertEqual({r["document_mode"] for r in rows},{"managed","external"})
        saves=[r for r in rows if r["name"]=="save_scene"]
        self.assertEqual(len(saves),2)
        self.assertNotEqual(saves[0]["contract_sha256"],saves[1]["contract_sha256"])
        self.assertTrue(all(r["runtime_enabled"] is False for r in rows))

    def test_direct_reader_manifest_is_descriptive(self):
        graph=build_genome({"capabilities":[]},contracts())
        rows=graph["operational_inventory"]["capabilities"]
        readers=[r for r in rows if r.get("kind")=="native_signature" and r["effect"]=="read"]
        self.assertEqual(len(readers),len({r["id"] for r in readers}))
        self.assertTrue(all(r["effect"]=="read" and not r["runtime_enabled"] for r in readers))
        self.assertEqual(next(r for r in readers if r["method"]=="GetUp")["ownership"],"borrowed_scoped_result")
        self.assertEqual(next(r for r in readers if r["method"]=="GetPoint")["guard"],"point_index")
        writers=[r for r in rows if r.get("kind")=="native_signature" and r["effect"]=="write"]
        self.assertTrue(all(r["effect"]=="write" and not r["runtime_enabled"] for r in writers))
        self.assertEqual(next(r for r in writers if r["method"]=="SetRelPos")["readback"],"get_transform")
        self.assertEqual(len(readers),20);self.assertEqual(len(writers),8)
        bulk=next(r for r in writers if r["method"]=="SetAllPoints")
        self.assertEqual(bulk["input_schema"]["properties"]["a0"]["maxItems"],4096)
        external=[r for r in rows if r["document_mode"]=="external"]
        self.assertFalse({"invoke_sdk_reader","invoke_sdk_writer","get_point","set_point","rename_object","get_polygon","set_polygon"} & {r["name"] for r in external})
        self.assertEqual(next(r for r in external if r["name"]=="set_transform")["kind"],"composition")
        self.assertEqual(next(r for r in external if r["name"]=="get_parameter")["kind"],"native_property_binding")
        point=next(r for r in readers if r["method"]=="GetPoint")
        self.assertEqual(point["input_schema"]["required"],["receiver_id","a0"])
        self.assertEqual(point["input_schema"]["properties"]["a0"]["minimum"],0)

    def test_reject_mismatched_identity_and_write_alias(self):
        rows=contracts()
        read=next(r for r in rows if r["opcode"]==6)
        read["id"]="ob:"+"0"*32
        with self.assertRaises(ValueError): generated_routes(rows)
        rows=contracts()
        write=next(r for r in rows if r["opcode"]==5)
        write["id"]=write["related_signature_id"]
        with self.assertRaises(ValueError): generated_routes(rows)
        with self.assertRaises(ValueError): build_genome({"capabilities":[{"id":"ob:"+"0"*32,"signature":"x"}]},contracts())
if __name__=="__main__": unittest.main()
