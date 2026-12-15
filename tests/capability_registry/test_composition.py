import copy
import unittest
from capability_registry.composition import composition_catalog, compile_recipe, expand, collect, RECIPES
from capability_registry.scene_catalog import contracts
from capability_registry.genome import build_genome

class CompositionTests(unittest.TestCase):
    def test_recipes_compile_to_canonical_dependencies(self):
        rows=contracts()
        by_name={r["name"]:r for r in rows}
        read,write,create=composition_catalog(rows)
        self.assertFalse(read["requires_transaction"])
        self.assertTrue(write["requires_transaction"])
        self.assertEqual([s["capability_id"] for s in read["steps"]],
            [by_name[n]["id"] for n in ("get_position","get_rotation","get_scale")])
        args={"object_id":"a"*32+":1","position":[1,2,3],"rotation_mrad":[0,0,0],"scale_permille":[1000]*3}
        expanded=expand(write,args)
        self.assertEqual([a for _,a in expanded],[{"object_id":args["object_id"],key:args[key]} for key in ("position","rotation_mrad","scale_permille")])
        self.assertEqual(collect(write,[{"position":[1,2,3]},{"rotation_mrad":[0,0,0]},{"scale_permille":[1000]*3}]),{k:v for k,v in args.items() if k!="object_id"})
        self.assertEqual(build_genome({},rows)["compositions"],[read,write,create])
        flow=expand(create,{"kind":"cube","parent_id":"","position":[1,2,3]},start_sequence=17,object_identity=lambda i:"a"*32+":"+str(i))
        self.assertEqual(flow[1][1],{"object_id":"a"*32+":18","position":[1,2,3]})
        with self.assertRaises(ValueError): expand(create,{"kind":"cube","parent_id":"","position":[1,2,3]})
        with self.assertRaises(ValueError): compile_recipe(rows,("bad","write","bad",("set_position","create_object"),{"set_position":{"object_id":("create_object","object_id")}}))
        self.assertTrue(all(r["runtime_enabled"] is False for r in (read,write)))
    def test_reject_invalid_recipes(self):
        rows=contracts()
        for steps in (("get_position","missing"),("get_position","get_position"),("get_position","set_scale"),("get_position","render_preview"),("get_position","inspect_transform")):
            with self.assertRaises(ValueError): compile_recipe(rows,("bad","read","bad",steps))
        changed=copy.deepcopy(rows)
        next(r for r in changed if r["name"]=="get_scale")["runtime_enabled"]=True
        with self.assertRaises(ValueError): compile_recipe(changed,RECIPES[0])
        changed=copy.deepcopy(rows)
        next(r for r in changed if r["name"]=="get_rotation")["input_types"]["object_id"]="scalar_value"
        with self.assertRaises(ValueError): compile_recipe(changed,RECIPES[0])
        read=composition_catalog(rows)[0]
        with self.assertRaises(ValueError): expand(read,{"object_id":"id","extra":1})
        with self.assertRaises(ValueError): collect(read,[{"position":[1,2,3]}])
        with self.assertRaises(ValueError): collect(read,[{"position":[1,2,3]},{"position":[1,2,3]},{"scale_permille":[1000]*3}])
if __name__=="__main__": unittest.main()
