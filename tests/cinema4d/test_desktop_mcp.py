"""Desktop transport and real MCP stdio tests with a synthetic native owner.

These fixtures do not establish SDK compilation or licensed GUI behavior.
"""
import asyncio
import json
import struct
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from capability_registry.desktop import rows
from capability_registry.external import rows as external_rows
from capability_registry.scene_catalog import contracts
from host.cinema4d import desktop_mcp as desktop
from host.cinema4d.native_wire import HEADER,RESULT_HEADER,encode_request
from host.cinema4d.plugin_bundle import package,digest

class Fixture:
    """Independently model the tiny static scene used by the desktop smoke."""
    def __init__(self,root,corrupt_world=False):
        self.root=Path(root);self.corrupt_world=corrupt_world
        self.archive=self.root/'sdk.zip';self.archive.write_bytes(b'synthetic SDK identity')
        self.source=self.root/'module/omnibridge_probe';self.source.mkdir(parents=True)
        (self.source/'omnibridge_probe.xdl64').write_bytes(b'synthetic module identity')
        catalog=self.root/'catalog.json'
        catalog.write_text(json.dumps({'schema_version':1,'evidence':'scene_reviewed_contracts_sdk_syntax',
            'sdk_archive_sha256':digest(self.archive),'runtime_enabled':False,'capabilities':[
                {**row,'syntax_symbols_observed':True if row['native_symbols'] else None} for row in contracts()]}))
        self.bundle=self.root/'bundle'
        package(self.root/'module',catalog,self.bundle,sdk_sha256=digest(self.archive),
                host_version='2027.1.1',source_sha='1'*40)
        self.directory=desktop.prepare(self.root/'sessions')
        self.nonce=self.directory.name[5:]
        self.grant=(self.directory/'desktop.session').read_bytes()
        self.binary=self.bundle/'module/omnibridge_probe/omnibridge_probe.xdl64'
        self.ready()
        self.stop=threading.Event();self.error=None;self.calls=[];self.objects={};self.detached={}

    def ready(self,version='2027101',binary=None):
        (self.directory/'desktop.ready').write_bytes(('OBD1 '+self.nonce+' '+version+'\n'+str(binary or self.binary)).encode('utf-8'))

    @staticmethod
    def arguments(raw):
        values=[];offset=32
        for _ in range(raw[28]):
            tag=raw[offset];offset+=1
            if tag in (1,6):value=struct.unpack_from('<i' if tag==1 else '<I',raw,offset)[0];offset+=4
            elif tag==3:value=list(struct.unpack_from('<3d',raw,offset));offset+=24
            elif tag==5:value=bool(raw[offset]);offset+=1
            elif tag==7:
                size=struct.unpack_from('<H',raw,offset)[0];offset+=2
                value=raw[offset:offset+size].decode('ascii');offset+=size
            elif tag==8:value=None
            else:raise AssertionError('unexpected fixture argument tag')
            values.append(value)
        assert offset==len(raw)
        return values

    def dispatch(self,raw):
        _,sequence,signature,receiver,_=HEADER.unpack_from(raw)
        method=next(r['method'] for r in rows() if r['id']=='ob:'+signature.hex())
        values=self.arguments(raw);self.calls.append(method)
        tag=8;payload=b''
        if method=='alloc_object':
            ident=0x40000000+self.calls.count('alloc_object')
            self.detached[ident]=values[0];tag=6;payload=struct.pack('<I',ident)
        elif method=='insert_object':
            ident=len(self.objects)+1
            self.objects[ident]={'type':self.detached.pop(values[0]),'parent':values[1],
                                 'name':'Object','pos':[0.,0.,0.]}
            tag=6;payload=struct.pack('<I',ident)
        elif method=='set_name':self.objects[receiver]['name']=values[0]
        elif method=='set_pos':self.objects[receiver]['pos']=values[0]
        elif method in ('get_pos','abs_pos'):
            tag=3;payload=struct.pack('<3d',*self.objects[receiver]['pos'])
        elif method=='get_mg':
            obj=self.objects[receiver];pos=obj['pos'][:];parent=obj['parent']
            while parent and not self.corrupt_world:
                obj=self.objects[parent];pos=[a+b for a,b in zip(pos,obj['pos'])];parent=obj['parent']
            tag=4;payload=struct.pack('<12d',*(pos+[1.,0.,0.,0.,1.,0.,0.,0.,1.]))
        elif method=='get_name':
            name=self.objects[receiver]['name'].encode();tag=7;payload=struct.pack('<H',len(name))+name
        else:raise AssertionError('unexpected fixture method '+method)
        return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,0,tag)+payload

    def run(self):
        try:
            deadline=time.monotonic()+30;sequence=1;claimed=False
            while not self.stop.is_set() and time.monotonic()<deadline:
                if (self.directory/'desktop.stop').exists():
                    assert (self.directory/'desktop.stop').read_bytes()==self.grant
                    desktop.publish(self.directory/'desktop.closed',b'OBD1 '+self.nonce.encode());return
                if not claimed and (self.directory/'desktop.claim').exists():
                    assert (self.directory/'desktop.claim').read_bytes()==self.grant
                    desktop.publish(self.directory/'desktop.accepted',b'OBD1 '+self.nonce.encode());claimed=True
                request=self.directory/f'{sequence}.request'
                if claimed and request.is_file():
                    desktop.publish(self.directory/f'{sequence}.response',self.dispatch(request.read_bytes()))
                    sequence+=1
                self.stop.wait(.005)
        except BaseException as exc:self.error=exc

class DesktopTests(unittest.TestCase):
    def test_prepare_is_private_single_use_and_never_prints_bearer(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=desktop.prepare(tmp);b=desktop.prepare(tmp)
            self.assertNotEqual(a,b)
            self.assertEqual(len(list(a.iterdir())),1)
            self.assertIsNotNone(desktop.GRANT.fullmatch((a/'desktop.session').read_bytes()))
            if desktop.os.name!='nt':self.assertEqual(a.stat().st_mode&0o777,0o700)
            worker=desktop.DesktopWorker(a)
            worker.close()
            self.assertFalse((a/'desktop.stop').exists())
            (a/'desktop.session').write_bytes(b'bad grant')
            with self.assertRaises(ValueError):desktop.DesktopWorker(a)

    def test_identity_checks_precede_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture=Fixture(tmp);worker=desktop.DesktopWorker(fixture.directory)
            with self.assertRaises(ValueError):worker.connect(fixture.bundle,fixture.archive,source_sha='2'*40)
            ready=fixture.directory/'desktop.ready'
            ready.write_bytes(ready.read_bytes().replace(b'\n',b'\r\n'))
            with self.assertRaises(ValueError):worker.connect(fixture.bundle,fixture.archive,source_sha='1'*40)
            fixture.ready(version='2027000')
            with self.assertRaises(ValueError):worker.connect(fixture.bundle,fixture.archive,source_sha='1'*40)
            fixture.ready(binary=fixture.source/'omnibridge_probe.xdl64')
            with self.assertRaises(ValueError):worker.connect(fixture.bundle,fixture.archive,source_sha='1'*40)
            self.assertFalse((fixture.directory/'desktop.claim').exists())
            self.assertFalse(hasattr(worker.process,'terminate'))
            self.assertFalse(hasattr(worker.process,'kill'))

    def test_catalog_and_native_preflight_have_the_same_limited_surface(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker=desktop.DesktopWorker(desktop.prepare(tmp));bindings=desktop.DesktopBindings(worker)
            self.assertEqual(set(bindings.rows),{r['id'] for r in rows()})
            allocate=next(r for r in bindings.rows.values() if r['method']=='alloc_object')
            for value in ('Omgplain',5159,True):
                with self.assertRaises(ValueError):bindings.prepare(allocate['id'],{
                    'receiver_id':worker.namespace+':document','arguments':[value]})
            save=next(r for r in external_rows() if r['method']=='save_copy')
            with self.assertRaises(ValueError):bindings.prepare(save['id'],{'receiver_id':worker.namespace+':document','arguments':[]})
            self.assertFalse(list(worker.directory.glob('*.request')))

    def test_closed_ui_session_cannot_issue_or_retry_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker=desktop.DesktopWorker(desktop.prepare(tmp),timeout=1)
            desktop.publish(worker.directory/'desktop.closed',b'OBD1 '+worker.nonce.encode())
            row=next(r for r in rows() if r['method']=='set_pos')
            with self.assertRaises(RuntimeError):worker.exchange_contextual(row['id'],1,[[1.,2.,3.]])
            self.assertTrue(worker.failed)
            with self.assertRaises(RuntimeError):worker.exchange_contextual(row['id'],1,[[4.,5.,6.]])
            self.assertFalse((worker.directory/'2.request').exists())
            self.assertFalse((worker.directory/'1.request').exists())

    def check_stdio(self,corrupt=False):
        import mcp
        actual=mcp.StdioServerParameters
        with tempfile.TemporaryDirectory() as tmp:
            fixture=Fixture(tmp,corrupt);thread=threading.Thread(target=fixture.run);thread.start()
            def parameters(**kwargs):
                # Test-only process bootstrap pins the synthetic bundle SHA.
                script='from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()'
                kwargs['args']=['-c',script,*kwargs['args'][2:]]
                return actual(**kwargs)
            args=SimpleNamespace(session=fixture.directory,bundle=fixture.bundle,archive=fixture.archive,startup_timeout=5)
            try:
                with patch.object(mcp,'StdioServerParameters',parameters):
                    if corrupt:
                        with self.assertRaises(ExceptionGroup):asyncio.run(desktop.smoke(args))
                    else:
                        result=asyncio.run(desktop.smoke(args))
                        self.assertTrue(result['verified']);self.assertEqual(result['world_position'],[-232.,100.,0.])
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive());self.assertIsNone(fixture.error)
                self.assertTrue((fixture.directory/'desktop.closed').is_file())
                self.assertEqual(len(fixture.objects),2)
                self.assertIn('get_mg',fixture.calls)
            finally:fixture.stop.set();thread.join(timeout=5)

    def test_real_mcp_stdio_discovers_creates_batches_and_verifies_scene(self):self.check_stdio()
    def test_real_mcp_smoke_rejects_incorrect_parent_world_transform(self):self.check_stdio(corrupt=True)

if __name__=='__main__':unittest.main()
