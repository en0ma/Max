import hashlib
import hmac
import unittest
from dataclasses import replace
from capability_registry.production import InstalledRoute,approved_routes,encoded,digest
from capability_registry.dispatcher import Handler
from capability_registry.linker import Context,Linker

CAP="ob:"+"a"*32
IDENTITY=("b"*64,"2027","c"*64)
KEY=b"k"*32
class ProductionTests(unittest.TestCase):
    def fixture(self):
        spec=InstalledRoute(CAP,"r","registered_command","read","d"*64,frozenset({"document"}),frozenset({"scene.read"}),Handler(lambda a:True,lambda a:{},lambda a,b:True))
        base={"route_id":"r","capability":CAP,"strategy":"registered_command","effect":"read","contract_sha256":"d"*64,"required_context":["document"],"required_permissions":["scene.read"]}
        evidence={"kind":"licensed_route_execution","fixture":False,"licensed":True,"identity":list(IDENTITY),"routes":[{**base,"verification_id":"run","success":1,"independent_readback":True}]}
        payload={"schema":1,"identity":list(IDENTITY),"issued":10,"expires":20,"evidence_sha256":digest(evidence),"routes":[{**base,"review_id":"review","verification_id":"run","equivalence_review":"review-equivalence"}]}
        return spec,evidence,payload
    def signed(self,payload):
        return {"payload":payload,"signature":hmac.new(KEY,encoded(payload),hashlib.sha256).hexdigest()}
    def test_signed_scoped_route(self):
        s,e,p=self.fixture()
        routes,_=approved_routes([s],self.signed(p),e,IDENTITY,KEY,now=15)
        ctx=Context(*IDENTITY,"s",frozenset({"document"}),frozenset({"capability:"+CAP,"effect:read","scene.read"}),True)
        self.assertEqual(Linker({"capabilities":[{"id":CAP}]},routes).resolve(CAP,ctx).status,"resolved")
        for now in (9,20):
            with self.assertRaises(ValueError): approved_routes([s],self.signed(p),e,IDENTITY,KEY,now=now)
        with self.assertRaises(ValueError): approved_routes([s],self.signed(p),e,IDENTITY,b"x"*32,now=15)
        with self.assertRaises(ValueError): approved_routes([replace(s,contract_sha256="f"*64)],self.signed(p),e,IDENTITY,KEY,now=15)
        with self.assertRaises(ValueError): approved_routes([replace(s,required_permissions=frozenset())],self.signed(p),e,IDENTITY,KEY,now=15)
    def test_fixture_and_unverified_denied(self):
        s,e,p=self.fixture()
        for bad in ({**e,"fixture":True},{**e,"licensed":False},{**e,"routes":[{**e["routes"][0],"independent_readback":False}]}):
            with self.assertRaises(ValueError): approved_routes([s],self.signed({**p,"evidence_sha256":digest(bad)}),bad,IDENTITY,KEY,now=15)
if __name__=="__main__": unittest.main()
