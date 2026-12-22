import copy
import unittest
from capability_registry.composition import composition_catalog, compile_recipe, expand, collect, resolve, ResultRef, RECIPES, recipe, step, inp, res, should_execute
from capability_registry.scene_catalog import contracts
from capability_registry.genome import build_genome

class CompositionTests(unittest.TestCase):
    def test_nested_recipes_and_actual_dataflow(self):
        rows=contracts()
        by_name={r["name"]:r for r in rows}
        read,write,create,copy_pos,conditional=composition_catalog(rows)
        self.assertFalse(read["requires_transaction"])
        self.assertTrue(write["requires_transaction"])
        self.assertEqual([s["capability_id"] for s in read["steps"]],
            [by_name[n]["id"] for n in ("get_position","get_rotation","get_scale")])
        args={"parent_id":"","position":[1,2,3],"rotation_mrad":[0,0,0],"scale_permille":[1000]*3,"enable_fillet":True}
        selected=expand(create,args)
        self.assertEqual(len(selected),5)
        self.assertEqual(len(expand(create,{**args,"enable_fillet":False})),4)
        self.assertEqual(selected[1][1]["object_id"],ResultRef("allocate","object_id"))
        oid="a"*32+":18"
        self.assertEqual(resolve(selected[1][1],{"allocate":{"object_id":oid}}),{"object_id":oid,"position":[1,2,3]})
        self.assertIn(write["id"],create["dependency_ids"])
        flow=expand(copy_pos,{"source_id":oid,"object_id":"a"*32+":19"})
        self.assertEqual(resolve(flow[1][1],{"read":{"position":[7,8,9]}})["position"],[7,8,9])
        self.assertEqual(collect(copy_pos,{"write":{"position":[7,8,9]}}),{"position":[7,8,9]})
        with self.assertRaises(ValueError): collect(copy_pos,{})
        with self.assertRaises(ValueError): expand(create,{**args,"enable_fillet":1})
        self.assertEqual(build_genome({},rows)["compositions"],[read,write,create,copy_pos,conditional])
        planned=expand(conditional,{"object_id":oid})
        self.assertEqual(len(planned),3)
        guards=planned[1][0]["runtime_guards"]
        self.assertTrue(should_execute(guards,{"read":{"value":True}}))
        self.assertFalse(should_execute(guards,{"read":{"value":False}}))
        with self.assertRaises(ValueError): should_execute(guards,{"read":{"value":1}})
        with self.assertRaises(ValueError): should_execute(guards,{})
    def test_topological_order_and_cycle(self):
        rows=contracts()
        definition=copy.deepcopy(RECIPES[-2])
        definition["steps"]={"write":definition["steps"]["write"],"read":definition["steps"]["read"]}
        compiled=compile_recipe(rows,definition)
        self.assertEqual([s["key"] for s in compiled["steps"]],["read","write"])
        definition["steps"]["read"]["after"]=["write"]
        with self.assertRaises(ValueError): compile_recipe(rows,definition)
    def test_fail_closed(self):
        rows=contracts()
        changed=copy.deepcopy(rows)
        next(r for r in changed if r["name"]=="get_scale")["runtime_enabled"]=True
        with self.assertRaises(ValueError): compile_recipe(changed,RECIPES[0])
        changed=copy.deepcopy(rows)
        next(r for r in changed if r["name"]=="get_rotation")["input_types"]["object_id"]="scalar_value"
        with self.assertRaises(ValueError): compile_recipe(changed,RECIPES[0])
        definition=copy.deepcopy(RECIPES[-2])
        definition["effect"]="read"
        with self.assertRaises(ValueError): compile_recipe(rows,definition)
        definition=copy.deepcopy(RECIPES[-2])
        definition["inputs"]["enabled"]="boolean"
        definition["steps"]["read"]["when"]=inp("enabled")
        with self.assertRaises(ValueError): compile_recipe(rows,definition)
        recursive=recipe("recursive","read","",{},{"loop":step("recursive",{})},{})
        with self.assertRaises(ValueError): composition_catalog(rows,(recursive,))
if __name__=="__main__": unittest.main()
