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
        self.stop=threading.Event();self.error=None;self.calls=[];self.objects={};self.detached={};self.materials={};self.tags={};self.leases={};self.lease=0x20000000
        self.corrupt_property=False;self.corrupt_assignment=False

    def ready(self,version='2027101',binary=None):
        (self.directory/'desktop.ready').write_bytes(('OBD1 '+self.nonce+' '+version+'\n'+str(binary or self.binary)).encode('utf-8'))

    @staticmethod
    def arguments(raw):
        values=[];offset=32
        for _ in range(raw[28]):
            tag=raw[offset];offset+=1
            if tag in (1,6):value=struct.unpack_from('<i' if tag==1 else '<I',raw,offset)[0];offset+=4
            elif tag==2:value=struct.unpack_from('<d',raw,offset)[0];offset+=8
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
        elif method=='alloc_material':
            ident=0x40000000+len(self.calls);self.detached[ident]=values[0]
            tag=6;payload=struct.pack('<I',ident)
        elif method=='insert_material':
            ident=100+len(self.materials);self.detached.pop(values[0]);self.materials[ident]={'type':'Mmaterial','name':'Material','color':False}
            tag=6;payload=struct.pack('<I',ident)
        elif method=='set_name':(self.objects if receiver in self.objects else self.materials)[receiver]['name']=values[0]
        elif method in ('description_at','parameter_get','parameter_set'):
            node=(self.objects if receiver in self.objects else self.materials)[receiver]
            definitions={'Ocube':('PRIM_CUBE_LEN','1000:23:0',[200.,200.,200.]),
                         'Osphere':('PRIM_SPHERE_RAD','1001:19:0',100.),
                         'Olight':('LIGHT_BRIGHTNESS','1002:19:0',1.),
                         'Ocamera':('CAMERA_FOCUS','1003:19:0',36.),
                         'Mmaterial':('MATERIAL_COLOR_COLOR','1004:23:0',[1.,1.,1.])}
            identifier,path,default=definitions[node['type']]
            if method=='description_at':
                assert values==['ident:'+identifier,0]
                raw=(path+'|'+identifier).encode();tag=7;payload=struct.pack('<H',len(raw))+raw
            else:
                assert values[0]==path
                if method=='parameter_set':node['parameter']=values[1];tag=5;payload=b'\x01'
                else:
                    result=node.get('parameter',default)
                    if self.corrupt_property and 'parameter' in node:result=[0.,0.,0.] if isinstance(result,list) else 0.
                    tag=3 if isinstance(result,list) else 2
                    payload=struct.pack('<3d',*result) if tag==3 else struct.pack('<d',result)
        elif method=='material_channel':
            tag=5;payload=bytes([self.materials[receiver]['color']])
        elif method=='set_material_channel':self.materials[receiver]['color']=values[2]
        elif method=='alloc_tag':
            ident=0x50000000+len(self.calls);self.detached[ident]=values[0]
            tag=6;payload=struct.pack('<I',ident)
        elif method=='insert_tag':
            self.detached.pop(values[0]);ident=len(self.tags)+1
            self.tags[ident]={'owner':receiver,'material':None};self.leases.clear();self.lease+=1;self.leases[self.lease]=ident
            tag=6;payload=struct.pack('<I',self.lease)
        elif method in ('first_tag','next_tag'):
            members=[key for key,value in self.tags.items() if value['owner']==(receiver if method=='first_tag' else self.tags[self.leases[receiver]]['owner'])]
            index=0 if method=='first_tag' else members.index(self.leases[receiver])+1
            ident=0
            if index<len(members):
                self.lease+=1;ident=self.lease;self.leases[ident]=members[index]
            tag=6;payload=struct.pack('<I',ident)
        elif method=='get_type':tag=1;payload=struct.pack('<i',5616)
        elif method=='texture_material':
            if receiver not in self.leases:return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,2,0)
            tag=6;payload=struct.pack('<I',self.tags[self.leases[receiver]]['material'] or 0)
        elif method=='set_texture_material':
            record=self.tags[self.leases[receiver]];assert record['material']==values[0]
            record['material']=None if self.corrupt_assignment else values[1];self.leases.clear()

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

    def test_authoring_preflight_blocks_unreviewed_factories_and_link_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker=desktop.DesktopWorker(desktop.prepare(tmp));bindings=desktop.DesktopBindings(worker)
            methods={row['method']:row for row in bindings.rows.values()}
            document=worker.namespace+':document';element=worker.namespace+':e1'
            for method,receiver,args in (
                ('alloc_material',document,[5703]),('alloc_tag',document,['Tweights']),
                ('parameter_set',element,['1000:133:0',{'kind':'link','value':None},0]),
                ('parameter_get',worker.namespace+':r268435457',['MULTIPASSOBJECT_TYPE',0]),
                ('parameter_set',worker.namespace+':t536870913',['1000:19:0',{'kind':'real','value':.5},0]),
            ):
                with self.assertRaises(ValueError):bindings.prepare(methods[method]['id'],{'receiver_id':receiver,'arguments':args})
            bindings.prepare(methods['parameter_set']['id'],{'receiver_id':element,'arguments':['1000:23:0',{'kind':'vector','value':[1.,.5,0.]},0]})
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

    def test_lifecycle_check_requires_correlated_close_and_never_dispatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=desktop.prepare(tmp);nonce=directory.name[5:]
            desktop.publish(directory/'desktop.closed',('OBD1 '+nonce).encode())
            result=desktop.lifecycle_check(directory,1)
            self.assertTrue(result['session_closed']);self.assertTrue(result['writes_blocked_before_dispatch'])
            self.assertFalse(list(directory.glob('*.request')))
            other=desktop.prepare(tmp)
            desktop.publish(other/'desktop.closed',('OBD1 '+'b'*32).encode())
            with self.assertRaises(ValueError):desktop.lifecycle_check(other,1)
            self.assertFalse(list(other.glob('*.request')))

    def check_stdio(self,corrupt=False,authoring=False,bad_property=False,bad_assignment=False):
        import mcp
        actual=mcp.StdioServerParameters
        with tempfile.TemporaryDirectory() as tmp:
            fixture=Fixture(tmp,corrupt);fixture.corrupt_property=bad_property;fixture.corrupt_assignment=bad_assignment;thread=threading.Thread(target=fixture.run);thread.start()
            def parameters(**kwargs):
                # Test-only process bootstrap pins the synthetic bundle SHA.
                script='from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()'
                kwargs['args']=['-c',script,*kwargs['args'][2:]]
                return actual(**kwargs)
            args=SimpleNamespace(session=fixture.directory,bundle=fixture.bundle,archive=fixture.archive,startup_timeout=5,command="authoring-smoke" if authoring else "smoke")
            try:
                with patch.object(mcp,'StdioServerParameters',parameters):
                    if corrupt or bad_property or bad_assignment:
                        with self.assertRaises(ExceptionGroup):asyncio.run(desktop.smoke(args))
                    else:
                        result=asyncio.run(desktop.smoke(args))
                        self.assertTrue(result['verified']);self.assertEqual(result['world_position'],[-232.,100.,0.])
                        if authoring:
                            self.assertTrue(result['authoring']['assignment_verified'])
                            self.assertEqual(len(result['authoring']['parameters']),5)
                            self.assertEqual(len(fixture.materials),1)
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive());self.assertIsNone(fixture.error)
                self.assertTrue((fixture.directory/'desktop.closed').is_file())
                self.assertEqual(len(fixture.objects),5 if authoring and not bad_property else 2)
                self.assertIn('get_mg',fixture.calls)
            finally:fixture.stop.set();thread.join(timeout=5)

    def test_authoring_mcp_edits_properties_creates_material_and_reacquires_tag(self):self.check_stdio(authoring=True)
    def test_authoring_rejects_wrong_native_parameter_readback(self):self.check_stdio(authoring=True,bad_property=True)
    def test_authoring_rejects_wrong_material_assignment(self):self.check_stdio(authoring=True,bad_assignment=True)

    def test_real_mcp_stdio_discovers_creates_batches_and_verifies_scene(self):self.check_stdio()
    def test_real_mcp_smoke_rejects_incorrect_parent_world_transform(self):self.check_stdio(corrupt=True)

if __name__=='__main__':unittest.main()
