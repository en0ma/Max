import copy
import unittest
from capability_registry.genome import build_genome, generated_read_routes
from capability_registry.registry import key_for, signature
from capability_registry.scene_catalog import contracts

class GenomeTests(unittest.TestCase):
    def test_join_preserves_research_and_review_boundaries(self):
        rows=contracts()
        aliases=generated_read_routes(rows)
        self.assertEqual({r["opcode"] for r in aliases.values()},{6,11,13,15})
        sig=signature("BaseObject","GetRelPos","Vector",())
        unrelated=signature("BaseObject","GetMg","Matrix",())
        research={"sdk_archive_sha256":"a"*64,"capabilities":[
            {"id":key_for(s),"signature":s,"best_evidence":"linked_export","runtime_enabled":False}
            for s in (sig,unrelated)]}
        graph=build_genome(research,rows)
        nodes={n["id"]:n for n in graph["signature_nodes"]}
        self.assertEqual(nodes[key_for(sig)]["research_observation"],research["capabilities"][0])
        self.assertEqual(len(nodes[key_for(sig)]["semantic_relationships"]),2)
        self.assertEqual(nodes[key_for(sig)]["acceptance_read_capability"],aliases[key_for(sig)]["semantic_capability_id"])
        self.assertIsNone(nodes[key_for(unrelated)]["acceptance_read_capability"])
        self.assertTrue(all(n["runtime_enabled"] is False for n in nodes.values()))
        self.assertFalse(graph["runtime_enabled"])
    def test_reject_mismatched_identity_and_write_alias(self):
        rows=contracts()
        read=next(r for r in rows if r["opcode"]==6)
        read["invocable_signature_id"]="ob:"+"0"*32
        with self.assertRaises(ValueError): generated_read_routes(rows)
        rows=contracts()
        write=next(r for r in rows if r["opcode"]==5)
        write["invocable_signature_id"]=write["related_signature_id"]
        with self.assertRaises(ValueError): generated_read_routes(rows)
        with self.assertRaises(ValueError): build_genome({"capabilities":[{"id":"ob:"+"0"*32,"signature":"x"}]},contracts())
if __name__=="__main__": unittest.main()
