import copy
import unittest
from capability_registry.scene_catalog import contracts
from capability_registry.scene_evidence import report,validate

class SceneEvidenceTests(unittest.TestCase):
    def test_exact_identity_contract_and_success_required(self):
        identity=("a"*64,"2027110","b"*64)
        counts={r["opcode"]:(1,0) for r in contracts()}
        count=len(counts)
        observed=report(identity,counts,fixture=False)
        self.assertTrue(validate(observed,identity,count))
        for change in ({"sdk_sha256":"c"*64},{"binary_sha256":"c"*64},{"host_build":"different"},{"contract_sha256":"0"*64},{"fixture":True},{"runtime_enabled":True}):
            self.assertFalse(validate({**observed,**change},identity,count))
        self.assertFalse(validate(observed,identity,count+1))
        corrupt=copy.deepcopy(observed)
        corrupt["capabilities"][0]["success"]=0
        corrupt["capabilities"][0]["rejected"]=1
        self.assertFalse(validate(corrupt,identity,count))
        corrupt=copy.deepcopy(observed)
        corrupt["capabilities"][0]["id"]=corrupt["capabilities"][1]["id"]
        self.assertFalse(validate(corrupt,identity,count))
if __name__=="__main__": unittest.main()
