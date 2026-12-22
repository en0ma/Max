from pathlib import Path
from types import SimpleNamespace
import unittest
from capability_registry.parameter_symbols import OBJECT_SYMBOLS as SYMBOLS,generated_header
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import encode_request


class SymbolTests(unittest.TestCase):
    def test_generated_sdk_symbols_match_and_typed_wire_preserves_identity(self):
        self.assertEqual(Path('native/cinema4d/module_template/source/omni_generated_parameter_symbols.h').read_text(),generated_header())
        calls=[];worker=SimpleNamespace(namespace='a'*32,sequence=0)
        def exchange(ident,receiver,values):
            encode_request(1,ident,receiver,values);calls.append(values);return 'verified',[True]
        worker.exchange_contextual=exchange
        session=ExternalSession(worker);ident=next(i for i,r in session.rows.items() if r['method']=='parameter_set')
        for symbol in SYMBOLS:
            result=session.invoke(ident,dict(receiver_id=worker.namespace+':e1',arguments=['1000:15:0',dict(kind='enum_symbol',value=symbol),0]))
            self.assertTrue(result['result']['value']);self.assertEqual(calls[-1][1],'enum:'+symbol)
        for receiver,symbol in ((worker.namespace+':t536870913',SYMBOLS[0]),(worker.namespace+':e1','private_or_unknown')):
            with self.assertRaises(ValueError):session.prepare(ident,dict(receiver_id=receiver,arguments=['1000:15:0',dict(kind='enum_symbol',value=symbol),0]))

    def test_external_world_matrix_reuses_the_desktop_canonical_identity(self):
        from capability_registry.external import rows
        from capability_registry.desktop import rows as desktop
        native=next(r for r in rows() if r['method']=='get_mg')
        other=next(r for r in desktop() if r['method']=='get_mg')
        self.assertEqual(native['id'],other['id'])
