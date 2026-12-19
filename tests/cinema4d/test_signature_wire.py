import unittest
from pathlib import Path
from host.cinema4d import rpc_lab as rpc
from binding_codegen.scene_headers import signature_routes_header
from capability_registry.scene_catalog import contracts

class SignatureWireTests(unittest.TestCase):
    def test_generated_table_is_canonical(self):
        path=Path(__file__).resolve().parents[2]/"native/cinema4d/module_template/source/omni_generated_signature_routes.h"
        self.assertEqual(path.read_text(encoding="utf-8"),signature_routes_header())

    def test_all_generated_routes_roundtrip(self):
        count=0
        for row in contracts():
            if row["execution_strategy"]!="generated_cpp":continue
            op=row["opcode"]
            ident=0 if op in (38,42) else 1
            xyz={5:(10000,10001,10002),12:(1000,1000,1000),14:(1000,1000,1000),43:(2,0,0),44:(1,0,0)}.get(op,(0,0,0))
            raw=rpc.scene_request(2,op,ident,*xyz)
            native=rpc.native_signature_request(raw)
            self.assertEqual(len(native),40)
            self.assertEqual(native[8:24].hex(),row["id"][3:])
            self.assertEqual(rpc.decode_signature_request(native),raw)
            bad=bytearray(native);bad[8]^=1
            with self.assertRaises(ValueError):rpc.decode_signature_request(bytes(bad))
            count+=1
        self.assertEqual(count,19)
        raw=rpc.scene_request(1,4,2)
        self.assertEqual(rpc.native_signature_request(raw),raw)

    def test_direct_reads_are_generated_from_reviewed_signatures(self):
        from capability_registry.scene_catalog import TRANSACTION_READS
        header=signature_routes_header()
        rows=[row for row in contracts() if row["execution_strategy"]=="generated_cpp" and row["effect"]=="read"]
        self.assertEqual(len(rows),16)
        self.assertTrue(all(row["opcode"] in TRANSACTION_READS for row in rows))
        for row in rows:
            self.assertIn('{"'+row["id"][3:]+'","'+row["native_readback_signature"]+'"',header)

    def test_direct_writers_have_independent_readback(self):
        from capability_registry.scene_catalog import TRANSACTION_WRITES
        header=signature_routes_header()
        rows=[r for r in contracts() if r["execution_strategy"]=="generated_cpp" and r["effect"]=="write"]
        self.assertEqual(len(rows),3)
        self.assertTrue(all(r["opcode"] in TRANSACTION_WRITES for r in rows))
        for r in rows:
            self.assertIn('{"'+r["id"][3:]+'","'+r["native_setter_signature"]+'","'+r["native_readback_signature"]+'"',header)
