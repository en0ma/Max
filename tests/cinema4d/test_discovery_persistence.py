import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from binding_codegen.discovery_owner import policy_digest
from host.cinema4d.discovery_persistence import PersistencePolicy
from host.cinema4d.sessions import Checkpoints

class DiscoveryPersistenceTests(unittest.TestCase):
    def test_reopened_document_and_binary_bound_policy(self):
        sdk="a"*64;binary="b"*64;identity=(sdk,"fixture",binary)
        writer="ob:"+"1"*32;getter="ob:"+"2"*32
        row={"id":writer,"readback_id":getter,"guard":"value_write","components":3,
             "result_type":"double","result_bounds":[-10,10]}
        evidence={"owner_reviews":[row],"owner_policy_verified":True,
                  "owner_policy_sha256":policy_digest(sdk,[row]),
                  "report":{"archive_sha256":sdk,"binary_sha256":binary},
                  "results":[{"id":i,"status":"linked_export"} for i in (writer,getter)]}
        def observe(doc,method,receiver):
            self.assertEqual(method,getter)
            return doc[receiver]
        policy=PersistencePolicy(identity,evidence,observe,"fixture-v1")
        journal=policy.journal();live={1:[1,2,3]}
        journal.record(live,writer,1,[1,2,3])
        reopened={1:[1,2,3]}
        journal.verify(reopened)
        with self.assertRaises(RuntimeError):journal.verify({1:[0,2,3]})
        with self.assertRaises(RuntimeError):journal.record(live,writer,1,[4,5,6])
        self.assertEqual(journal.snapshot()["entries"][0]["value"],[1,2,3])
        with tempfile.TemporaryDirectory() as tmp:
            store=Checkpoints(tmp,identity);key="c"*32;path,*_=store.paths(key)
            path.write_bytes(b"fixture")
            scene=SimpleNamespace(closed=True,transaction=None,seq=8,expected={1:{"position":[0,0,0]}},
                materials={},edit_state=lambda:{},doc=live,discovery_journal=journal)
            with self.assertRaises(ValueError):store.publish(key,scene)
            scene.discovery_save_verified=True
            store.publish(key,scene)
            data=store.load(key)
            restored=policy.journal(data["discovery"]);restored.verify(reopened)
            with self.assertRaises(RuntimeError):restored.verify({1:[1,2,0]})
            other=PersistencePolicy(identity,evidence,observe,"fixture-v2")
            with self.assertRaises(ValueError):other.journal(data["discovery"])
