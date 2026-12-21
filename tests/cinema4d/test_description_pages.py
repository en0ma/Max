import unittest
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import IndexBufferArgument,encode_request

def text(s):
    data=s.encode()
    return [len(data),*data]

class Pages(unittest.TestCase):
    namespace="d"*32
    sequence=0
    path="1001:19:0"

    def setUp(self):
        self.session=ExternalSession(self)
        self.ident=next(r["id"] for r in self.session.rows.values() if r["method"]=="description_at")

    def exchange_contextual(self,key,receiver,args):
        self.sequence+=1
        encode_request(self.sequence,key,receiver,args)
        self.last=args
        return "verified",[] if self.payload is None else [IndexBufferArgument(tuple(self.payload))]

    def read(self,selector,payload=None):
        self.payload=payload
        return self.session.invoke(self.ident,{"receiver_id":self.namespace+":e1","arguments":[selector,0]})["result"]["value"]

    def test_visible_rows(self):
        result=self.read({"offset":5000,"count":1},[1,0,5000,5001,1,*text(self.path),*text("LIGHT_COLOR"),*text("Lumière")])
        self.assertEqual(self.last,[IndexBufferArgument((5000,1)),0])
        self.assertEqual(result,{"rows":[{"path":self.path,"index":5000,"identifier":"LIGHT_COLOR","label":"Lumière"}],"next_offset":5001})
        self.assertEqual(self.read({"offset":5001,"count":12},[1,0,5001,-1,0]),{"rows":[],"next_offset":None})

    def test_opt_in_live_parent_groups_and_strict_version_bounds(self):
        selector=dict(offset=0,count=1,groups=True)
        result=self.read(selector,[2,0,0,-1,1,*text(self.path),-1,*text('Weight'),*text('2000:5:0')])
        self.assertEqual(result['rows'][0]['group'],'2000:5:0');self.assertEqual(self.last,[IndexBufferArgument((0,1,1)),0])
        with self.assertRaises(ValueError):self.read(dict(offset=0,count=9,groups=True))
        with self.assertRaises(ValueError):self.read(dict(offset=0,count=1,groups=False))
        with self.assertRaises(RuntimeError):self.read(selector,[1,0,0,-1,0])
        with self.assertRaises(RuntimeError):self.read(selector,[2,0,0,-1,1,*text(self.path),-1,-1,*text('invalid')])

    def test_choice_order_and_groups(self):
        selector={"choices":self.path,"offset":2,"count":4,"group":[1,0]}
        result=self.read(selector,[1,1,2,-1,4,4,1,*text("描画"),-1,2,0,4,3,-1,0,0,-1])
        self.assertEqual(self.last,[IndexBufferArgument((2,4,1,0)),0,self.path])
        self.assertEqual([r["kind"] for r in result["rows"]],["option","separator","group","unknown"])
        self.assertEqual(result["rows"][0]["label"],"描画")
        self.assertIsNone(self.read(selector))

    def test_malformed_requests_and_receipts(self):
        selector={"offset":0,"count":1,"choices":self.path}
        for change in ({"offset":False},{"count":13},{"group":[0]*9},{"choices":"bad"},{"group":[-1]},{"extra":1}):
            with self.assertRaises(ValueError):self.read({**selector,**change})
        for payload in ([1,1,0,1,0],[1,1,0,-1,1,2,1,1,255],[1,1,0,-1,1,1,1,0],
                        [1,1,0,-1,1,1,4,-1],[1,1,0,-1,0,1],[1,0,0,-1,0],[1,1,0,-1,1,2]):
            with self.assertRaises(RuntimeError):self.read(selector,payload)

    def test_advertised_schemas_cover_all_projections(self):
        try:from jsonschema import Draft202012Validator
        except ImportError:self.skipTest("optional JSON Schema validator")
        row=self.session.rows[self.ident]
        inputs=Draft202012Validator(row["input_schema"])
        outputs=Draft202012Validator(row["output_schema"])
        for selector,value in [
            (0,{"path":self.path,"label":"Name"}),
            ({"identifier_at":2},{"path":self.path,"identifier":None}),
            ({"metadata":self.path},{"path":self.path,"dtype":19,"unit":None,"animation":1,"editable":True,
                "enabled":True,"minimum":None,"maximum":[1,2,3],"minimum_exclusive":None,
                "maximum_exclusive":False,"step":1,"cycle_ids":[1,2]}),
            ({"offset":0,"count":1},{"rows":[{"index":0,"path":self.path,"identifier":"FIELD","label":"名前"}],"next_offset":1}),
            ({"offset":0,"count":1,"groups":True},{"rows":[{"index":0,"path":self.path,"identifier":None,"label":"Weight","group":"2000:5:0"}],"next_offset":None}),
            ({"offset":0,"count":1,"choices":self.path},{"rows":[{"index":0,"id":2,"kind":"option","label":"日本語"}],"next_offset":None})]:
            inputs.validate({"receiver_id":self.namespace+":e1","arguments":[selector,0]})
            outputs.validate({"value":value})
        self.assertFalse(outputs.is_valid({"value":{"rows":[]}}))

    def test_cycle_symbols_and_opaque_payloads(self):
        selector={"offset":0,"count":2,"choices":self.path}
        rows=self.read(selector,[2,1,0,-1,2,7,0,-1,*text("PLUGIN_MODE"),15,1,-4,9,0,-1,-1,9999,0])["rows"]
        self.assertEqual(rows[0]["symbol"],"PLUGIN_MODE")
        self.assertEqual(rows[0]["integer"],-4)
        self.assertEqual(rows[1]["kind"],"unknown")
        self.assertIsNone(rows[1]["integer"])
        with self.assertRaises(RuntimeError):self.read(selector,[2,1,0,-1,1,7,0,-1,-1,15,1])

    def test_typed_cycle_values(self):
        import struct
        def pairs(*values):
            return [limb for v in values for limb in struct.unpack(">ii",struct.pack(">d",v))]
        def payload(flag,*values):
            return [3,1,0,-1,1,7,0,-1,-1,99,flag,*values]
        selector={"offset":0,"count":1,"choices":self.path}
        for flag,raw,expected in ((7,[3,97,46,98],"a.b"),(2,[-1,1],"-4294967295"),(3,pairs(1.5),1.5),
                (4,pairs(1,-2,3),[1,-2,3]),(5,pairs(3,4),{"numerator":3,"denominator":4})):
            self.assertEqual(self.read(selector,payload(flag,*raw))["rows"][0]["value"],expected)
        self.assertEqual(self.read(selector,payload(6,*pairs(*range(12))))["rows"][0]["value"],list(range(12)))
        for raw in (payload(3,*pairs(float("nan"))),payload(5,*pairs(1,0)),payload(4,0)):
            with self.assertRaises(RuntimeError):self.read(selector,raw)
