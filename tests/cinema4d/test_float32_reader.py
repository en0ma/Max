"""Exact binary32 reader admission with the shared OB03 real wire type."""
import unittest
from types import SimpleNamespace

from binding_codegen.discovery_owner import generate
from capability_registry.registry import key_for
from host.cinema4d.discovery_mcp import schemas
from host.cinema4d.native_discovery_session import NativeDiscoverySession
from host.cinema4d.native_wire import WireReadBackend


class Float32Tests(unittest.TestCase):
    def test_policy_preflight_and_narrowing(self):
        sig='BaseObject::GetSample(Float32) const -> Float32'
        ident=key_for(sig)
        binding=dict(id=ident,signature=sig,receiver='BaseObject',arguments=['float'],components=1,result_type='float')
        review=dict(id=ident,signature=sig,guard='bounded_values',review_id='float-fixture',
                    argument_bounds=[[-1e38,1e38]],result_bounds=[-1e38,1e38])
        sdk='a'*64
        policy,_=generate([binding],dict(schema_version=1,archive_sha256=sdk,reviews=[review]),sdk)
        self.assertIn('ArgumentPolicy{Value::real,1',policy)
        session=NativeDiscoverySession.__new__(NativeDiscoverySession)
        session.namespace='b'*32
        session.worker=SimpleNamespace(sequence=0)
        session.rows={ident:{**binding,**review}}
        fields=schemas(session.rows[ident])[0]['properties']['arguments']['prefixItems']
        self.assertIn('Float32',fields[0]['description'])
        receiver=session.namespace+':1'
        backend=WireReadBackend(session.namespace,[binding],lambda *_:True,lambda *_:self.fail('unvalidated exchange'))
        for value in (0,1.25,-2.,2**-149,16777216):
            session.prepare(ident,dict(receiver_id=receiver,arguments=[value]))
            self.assertIs(type(session.convert(binding,[value])[0]),float)
        for value in (.1,True,1e-100,1e100,16777217,float('inf'),float('nan')):
            with self.assertRaises(ValueError):session.prepare(ident,dict(receiver_id=receiver,arguments=[value]))
            with self.assertRaises(ValueError):backend.read(ident,receiver,[value])
        self.assertEqual(backend.sequence,0)
