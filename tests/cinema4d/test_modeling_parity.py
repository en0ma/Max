import random
import tempfile
import unittest
from pathlib import Path
from host.cinema4d.modeling_parity import compare, decode, inventory, STEPS, CHAIN, run
from host.cinema4d.native_modeling_cases import grid
from capability_registry.modeling_commands import request


class DifferentialTests(unittest.TestCase):
    def setUp(self):
        p,f=grid()
        self.base=dict(points=p,faces=f,selected=[1,4],groups=[0,0,1,2,3,4,5,6,7])

    def test_random_permutations(self):
        rng=random.Random(12345)
        for _ in range(100):
            order=rng.sample(range(16),16)
            points=[self.base["points"][3*i+k]+rng.uniform(-1e-8,1e-8) for i in order for k in range(3)]
            faces=[]
            groups=[]
            active=[]
            for j,i in enumerate(rng.sample(range(9),9)):
                face=self.base["faces"][4*i:4*i+4]
                k=rng.randrange(4)
                faces.extend(order.index(v) for v in face[k:]+face[:k])
                groups.append(7-self.base["groups"][i])
                if i in self.base["selected"]:active.append(j)
            compare(self.base,dict(points=points,faces=faces,groups=groups,selected=active))

    def test_same_counts_do_not_prove_parity(self):
        p,f=grid()
        for change in (dict(points=[0.01]+p[1:]),dict(points=[float('nan')]+p[1:]),
                       dict(faces=f[:4][::-1]+f[4:]),dict(faces=[1,2,3,4]+f[4:]),
                       dict(selected=[1,5]),dict(selected=[4,4]),dict(groups=list(range(9)))):
            with self.assertRaises(ValueError):compare(self.base,{**self.base,**change})

    def test_coincident_seams_require_bijection(self):
        row=dict(points=[0,0,0,1,0,0,0,1,0,0,0,0],faces=[0,1,2,2,3,2,1,1],groups=[0,1],selected=[])
        compare(row,{**row,"faces":[3,1,2,2,0,2,1,1]})
        with self.assertRaises(ValueError):compare(row,{**row,"faces":[0,1,2,2,0,2,1,1]})

    def test_artifact_requires_exact_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"reference.txt"
            text="".join(f"{label} 3 1 0 0 0 1 0 0 0 1 0 0 1 2 2 1\n" for label in ["input",*STEPS])
            path.write_text(text)
            self.assertEqual(decode(path)["input"]["selected"],[0])
            for data in (text+text,text.split("\n",1)[1],text[:-4],text.replace("2 2 1\n","2 2 7\n")):
                path.write_text(data)
                with self.assertRaises(ValueError):decode(path)

    def test_no_offline_parity_claim(self):
        report=inventory(["MCOMMAND_NEW"])
        self.assertEqual(report["matched_commands"],0)
        self.assertFalse(report["workflow_matched"])
        self.assertFalse(next(r for r in report["commands"] if r["symbol"]=="MCOMMAND_NEW")["bound"])
        self.assertTrue(inventory(passed=CHAIN)["workflow_matched"])
        with self.assertRaises(ValueError):inventory(passed=["unknown"])

    def test_workflow_reuses_object_and_detects_first_difference(self):
        p,f=grid()
        expected={k:dict(points=p,faces=f,groups=list(range(9)),selected=[]) for k in ["input",*STEPS]}
        receivers={}
        def call(method,receiver,*args):
            if method=="modeling_command":
                request(*args)
                receivers[args[0]]=receiver
                return {"value":[] if args[0].startswith(("MCOMMAND_SELECT","MCOMMAND_DESELECT")) else True}
            return {"value":{"alloc_polygon":"lease","insert_object":object(),"set_name":None,
                "mesh_point_count":16,"mesh_face_count":9,"mesh_selection_slice":{"count":0,"indices":[]},
                "mesh_point_slice":p,"mesh_face_slice":f,"mesh_group_slice":list(range(9))}[method]}
        run(call,"doc",expected)
        self.assertEqual(len({receivers[STEPS[k]] for k in CHAIN}),1)
        expected["reverse"]["selected"]=[0]
        with self.assertRaisesRegex(RuntimeError,"MCOMMAND_REVERSENORMALS"):run(call,"doc",expected)
