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
from fractions import Fraction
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
        self.tracks={};self.track_leases={};self.track_lease=0x34000000;self.corrupt_uv=False;self.corrupt_key_edit=False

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
            elif tag in (14,15):
                size=struct.unpack_from('<I',raw,offset)[0];offset+=4
                value=list(struct.unpack_from('<'+str(size)+('d' if tag==14 else 'I'),raw,offset))
                offset+=size*(8 if tag==14 else 4)
            elif tag==11:
                n,d=struct.unpack_from('<2d',raw,offset);offset+=16
                value=Fraction(int(n),int(d))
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
            if isinstance(self.objects[ident]['type'],dict):self.objects[ident]['mesh']=self.objects[ident]['type']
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
                         'Mmaterial':('MATERIAL_COLOR_COLOR','1004:23:0',[1.,1.,1.]),
                         'Onull':('ID_BASEOBJECT_REL_ROTATION','903:23:0',[0.,0.,0.]),
                         'Otorus':('PRIM_TORUS_OUTERRAD','1005:19:0',18.),
                         'Ocylinder':('PRIM_CYLINDER_RADIUS','1007:19:0',3.)}
            if method=='description_at' and values[0]=='ident:PRIM_TORUS_INNERRAD':definition=('PRIM_TORUS_INNERRAD','1006:19:0',3.)
            elif method=='description_at' and values[0]=='ident:PRIM_CYLINDER_HEIGHT':definition=('PRIM_CYLINDER_HEIGHT','1008:19:0',72.)
            elif method!='description_at' and values[0] in node.get('definitions',{}):definition=node['definitions'][values[0]]
            else:definition=definitions[node['type']]
            node.setdefault('definitions',{})[definition[1]]=definition
            identifier,path,default=definition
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
            kind=self.detached.pop(values[0]);ident=len(self.tags)+1
            self.tags[ident]={'owner':receiver,'material':None,'kind':kind};self.leases.clear();self.lease+=1;self.leases[self.lease]=ident
            tag=6;payload=struct.pack('<I',self.lease)
        elif method in ('first_tag','next_tag'):
            members=[key for key,value in self.tags.items() if value['owner']==(receiver if method=='first_tag' else self.tags[self.leases[receiver]]['owner'])]
            index=0 if method=='first_tag' else members.index(self.leases[receiver])+1
            ident=0
            if index<len(members):
                self.lease+=1;ident=self.lease;self.leases[ident]=members[index]
            tag=6;payload=struct.pack('<I',ident)
        elif method=='get_type':tag=1;payload=struct.pack('<i',5616 if self.tags[self.leases[receiver]]['kind']=='Ttexture' else 5612)
        elif method=='texture_material':
            if receiver not in self.leases:return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,2,0)
            tag=6;payload=struct.pack('<I',self.tags[self.leases[receiver]]['material'] or 0)
        elif method=='set_texture_material':
            record=self.tags[self.leases[receiver]];assert record['material']==values[0]
            record['material']=None if self.corrupt_assignment else values[1];self.leases.clear()

        elif method=='alloc_polygon':
            assert len(values)==4 and len(values[2])==3*values[0] and len(values[3])==4*values[1]
            ident=0x40000000+len(self.calls);self.detached[ident]={'points':values[2],'faces':values[3]}
            tag=6;payload=struct.pack('<I',ident)
        elif method in ('mesh_point_count','mesh_face_count'):
            field='points' if method=='mesh_point_count' else 'faces';width=3 if field=='points' else 4
            tag=1;payload=struct.pack('<i',len(self.objects[receiver]['mesh'][field])//width)
        elif method in ('mesh_point_slice','mesh_face_slice'):
            field='points' if method=='mesh_point_slice' else 'faces';width=3 if field=='points' else 4
            array=self.objects[receiver]['mesh'][field][values[0]*width:(values[0]+values[1])*width]
            tag=14 if field=='points' else 15
            payload=struct.pack('<I',len(array))+struct.pack('<'+str(len(array))+('d' if tag==14 else 'I'),*array)
        elif method=='alloc_spline':
            ident=0x40000000+len(self.calls);self.detached[ident]={'points':values[0],'faces':[]}
            tag=6;payload=struct.pack('<I',ident)
        elif method=='modeling_description':
            tag=15;payload=struct.pack('<II',1,0)
        elif method=='mesh_selection_slice':
            selected=self.objects[receiver].get('selection',[])
            array=[len(selected),*selected[values[1]:values[1]+values[2]]]
            tag=15;payload=struct.pack('<I',len(array))+struct.pack('<'+str(len(array))+'I',*array)
        elif method=='mesh_point_write':
            points=self.objects[receiver]['mesh']['points'];points[3*values[0]:3*values[0]+len(values[1])]=values[1]
            tag=5;payload=b'\x01'
        elif method=='modeling_command':
            node=self.objects[receiver];mesh=node['mesh'];command,mode,selection,options=values
            if command=='MCOMMAND_SELECTALL':
                node['selection']=list(range(len(mesh['faces'])//4));array=node['selection']
                tag=15;payload=struct.pack('<I',len(array))+struct.pack('<'+str(len(array))+'I',*array)
            elif command=='MCOMMAND_DESELECTALL':
                node['selection']=[];tag=15;payload=struct.pack('<I',0)
            elif command=='ID_MODELING_EXTRUDE_TOOL':
                assert mode==1 and selection==[4] and options[0]==15.
                face=mesh['faces'][16:20];start=len(mesh['points'])//3
                for index in face:mesh['points'].extend([*mesh['points'][3*index:3*index+2],15.])
                mesh['faces'][16:20]=list(range(start,start+4))
                for j in range(4):mesh['faces'].extend([face[j],face[(j+1)%4],start+(j+1)%4,start+j])
                tag=5;payload=b'\x01'
            elif command=='MCOMMAND_TRIANGULATE':
                triangles=[]
                for i in range(0,len(mesh['faces']),4):
                    a,b,c,d=mesh['faces'][i:i+4];triangles.extend([a,b,c,c,a,c,d,d])
                mesh['faces']=triangles;tag=5;payload=b'\x01'
            elif command=='MCOMMAND_SPLINE_REVERSE':
                mesh['points']=[v for i in reversed(range(0,len(mesh['points']),3)) for v in mesh['points'][i:i+3]]
                tag=5;payload=b'\x01'
            else:raise AssertionError(command)
        elif method=='mesh_project_uv':
            self.objects[receiver]['uv']=[0.,0.,0.,1.,0.,0.,1.,1.,0.,1.,1.,0.]
            tag=5;payload=b'\x01'
        elif method=='mesh_uv_write':
            assert values[0]==0;self.objects[receiver]['uv']=values[1]
            if self.corrupt_uv:self.objects[receiver]['uv'][0]+=1
            tag=5;payload=b'\x01'
        elif method=='mesh_uv_slice':
            array=self.objects[receiver]['uv'];tag=14
            payload=struct.pack('<I',len(array))+struct.pack('<'+str(len(array))+'d',*array)
        elif method=='get_fps':tag=1;payload=struct.pack('<i',30)
        elif method in ('get_min_time','get_max_time','get_time'):
            tag=2;payload=struct.pack('<d',3. if method=='get_max_time' else 0.)
        elif method=='set_rot':self.objects[receiver]['rot']=values[0]
        elif method=='alloc_track':
            ident=0x70000000+len(self.calls);self.detached[ident]={'path':values[0]+':'+str(values[1]),'keys':{}}
            tag=6;payload=struct.pack('<I',ident)
        elif method=='insert_track':
            record=self.detached.pop(values[0]);record['owner']=receiver
            ident=len(self.tracks)+1;self.tracks[ident]=record
            self.track_leases.clear();self.track_lease+=1;self.track_leases[self.track_lease]=ident
            tag=6;payload=struct.pack('<I',self.track_lease)
        elif method in ('first_track','next_track'):
            owner=receiver if method=='first_track' else self.tracks[self.track_leases[receiver]]['owner']
            members=[k for k,v in self.tracks.items() if v['owner']==owner]
            index=0 if method=='first_track' else members.index(self.track_leases[receiver])+1
            ident=0
            if index<len(members):
                self.track_lease+=1;ident=self.track_lease;self.track_leases[ident]=members[index]
            tag=6;payload=struct.pack('<I',ident)
        elif method in ('track_description','track_add_key','track_curve','curve_value','track_set_key','track_move_key','track_delete_key'):
            record=self.tracks[self.track_leases[receiver]]
            if method=='track_description':
                data=record['path'].encode();tag=7;payload=struct.pack('<H',len(data))+data
            elif method=='track_add_key':
                assert values[2]=='LINEAR';record['keys'][values[0]]=values[1];self.track_leases.clear()
                tag=2;payload=struct.pack('<d',values[1])
            elif method=='track_curve':
                keys=sorted(record['keys'].items());data=[len(keys),values[0],1,0,0,0]
                for frame,value in keys[values[0]:values[0]+values[1]]:
                    at=Fraction(frame,30);data.extend([at.numerator,at.denominator,value,1,0,1,0,0,1,0])
                tag=14;payload=struct.pack('<I',len(data))+struct.pack('<'+str(len(data))+'d',*data)
            elif method in ('track_set_key','track_move_key','track_delete_key'):
                before=values[0];frame=Fraction(int(before[0]),int(before[1]))*30
                if record['keys'].get(frame)!=before[2]:return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,3,0)
                if method=='track_delete_key':
                    del record['keys'][frame];tag=5;payload=b'\x01'
                else:
                    after=values[1] if method=='track_set_key' else [values[1].numerator,values[1].denominator,*before[2:]]
                    del record['keys'][frame];record['keys'][Fraction(int(after[0]),int(after[1]))*30]=after[2]
                    data=before+after
                    if self.corrupt_key_edit:data[12]+=1
                    tag=14;payload=struct.pack('<I',len(data))+struct.pack('<'+str(len(data))+'d',*data)
                self.track_leases.clear()
            else:
                frame=values[0]*30;keys=sorted(record['keys'].items())
                left,right=next((a,b) for a,b in zip(keys,keys[1:]) if a[0]<=frame<=b[0])
                value=left[1]+(right[1]-left[1])*(frame-left[0])/(right[0]-left[0])
                tag=2;payload=struct.pack('<d',value)
        elif method=='save_copy':
            (self.directory/'external-result.c4d').write_bytes(b'synthetic cloned scene')
            tag=5;payload=b'\x01'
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
            deadline=time.monotonic()+getattr(self,"owner_timeout",30);sequence=1;claimed=False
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
            save=next(r for r in external_rows() if r['method']=='evaluate')
            with self.assertRaises(ValueError):bindings.prepare(save['id'],{'receiver_id':worker.namespace+':document','arguments':[]})
            self.assertFalse(list(worker.directory.glob('*.request')))

    def test_authoring_preflight_blocks_unreviewed_factories_and_link_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker=desktop.DesktopWorker(desktop.prepare(tmp));bindings=desktop.DesktopBindings(worker)
            methods={row['method']:row for row in bindings.rows.values()}
            document=worker.namespace+':document';element=worker.namespace+':e1'
            for method,receiver,args in (
                ('alloc_material',document,[5703]),('alloc_tag',document,['Trigidbody']),
                ('parameter_set',element,['1000:133:0',{'kind':'link','value':None},0]),
                ('parameter_get',worker.namespace+':r268435457',['MULTIPASSOBJECT_TYPE',0]),
                ('parameter_set',worker.namespace+':t536870913',['1000:19:0',{'kind':'real','value':.5},0]),
            ):
                with self.assertRaises(ValueError):bindings.prepare(methods[method]['id'],{'receiver_id':receiver,'arguments':args})
            bindings.prepare(methods['parameter_set']['id'],{'receiver_id':element,'arguments':['1000:23:0',{'kind':'vector','value':[1.,.5,0.]},0]})
            self.assertFalse(list(worker.directory.glob('*.request')))

    def test_modeling_and_animation_preflight_blocks_unreviewed_contexts(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker=desktop.DesktopWorker(desktop.prepare(tmp));bindings=desktop.DesktopBindings(worker)
            methods={row['method']:row for row in bindings.rows.values()};doc=worker.namespace+':document';node=worker.namespace+':e1'
            for command in ('MCOMMAND_UNKNOWN',):
                for method,args in (('modeling_description',[command]),('modeling_command',[command,'all',[],{}])):
                    with self.assertRaises(ValueError):bindings.prepare(methods[method]['id'],{'receiver_id':doc if method=='modeling_description' else node,'arguments':args})
            for command,mode,args in (('MCOMMAND_JOIN','polygon',{}),('MCOMMAND_SPLIT','all',{'MDATA_SPLIT_KEEPPOLYGONS':True})):
                with self.assertRaises(ValueError):bindings.prepare(methods['modeling_command']['id'],{'receiver_id':node,'arguments':[command,mode,[],args]})
            for receiver in (worker.namespace+':t536870913',doc):
                with self.assertRaises(ValueError):bindings.prepare(methods['mesh_uv_write']['id'],{'receiver_id':receiver,'arguments':[0,[0.]*12]})
            key={'time':{'numerator':0,'denominator':1},'kind':'int32','value':1}
            with self.assertRaises(ValueError):bindings.prepare(methods['track_delete_key']['id'],{'receiver_id':worker.namespace+':a872415233','arguments':[key]})
            policies=methods['modeling_command']['native_command_policies']
            self.assertEqual(set(policies),set(desktop.MODELING_COMMANDS))
            self.assertIn('MCOMMAND_JOIN',methods['modeling_command']['input_schema']['properties']['arguments']['prefixItems'][0]['enum'])
            self.assertFalse(list(worker.directory.glob('*.request')))

    def test_terminal_copy_requires_native_success_and_a_regular_artifact(self):
        for fault in (None,'false','missing','symlink','hardlink','status'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as tmp:
                worker=desktop.DesktopWorker(desktop.prepare(tmp))
                worker.identity=('a'*64,'2027101','b'*64)
                bindings=desktop.DesktopBindings(worker)
                row=next(r for r in bindings.rows.values() if r['method']=='save_copy')
                args={'receiver_id':worker.namespace+':document','arguments':[]}
                def exchange(ident,receiver,values):
                    self.assertEqual(values,[]);self.assertEqual(receiver,0x7fffffff)
                    worker.sequence+=1
                    path=worker.directory/'external-result.c4d'
                    if fault=='symlink':path.symlink_to(worker.directory/'desktop.session')
                    elif fault=='hardlink':desktop.os.link(worker.directory/'desktop.session',path)
                    elif fault!='missing':path.write_bytes(b'synthetic scene')
                    return ('rejected' if fault=='status' else 'verified'),[fault!='false']
                worker.exchange_contextual=exchange
                if fault is None:
                    report=bindings.invoke(row['id'],args)
                    self.assertTrue(report['result']['value'])
                    receipt=json.loads((worker.directory/'desktop-artifact.json').read_text())
                    self.assertEqual(receipt['mode'],'desktop_native_clone_copy')
                    self.assertEqual(receipt['identity'],list(worker.identity))
                    self.assertFalse((worker.directory/'external-input.c4d').exists())
                else:
                    with self.assertRaises((RuntimeError,ValueError)):bindings.invoke(row['id'],args)
                    self.assertTrue(worker.failed)
                    self.assertFalse((worker.directory/'desktop-artifact.json').exists())
                self.assertTrue(bindings.closed)
                with self.assertRaises(ValueError):bindings.invoke(row['id'],args)
                self.assertEqual(worker.sequence,1)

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

    def check_stdio(self,corrupt=False,authoring=False,bad_property=False,bad_assignment=False,bell=False,modeling=False,animation=False,bad_uv=False,bad_key=False):
        import mcp
        actual=mcp.StdioServerParameters
        with tempfile.TemporaryDirectory() as tmp:
            fixture=Fixture(tmp,corrupt);fixture.corrupt_property=bad_property;fixture.corrupt_assignment=bad_assignment;fixture.corrupt_uv=bad_uv;fixture.corrupt_key_edit=bad_key;thread=threading.Thread(target=fixture.run);thread.start()
            def parameters(**kwargs):
                # Test-only process bootstrap pins the synthetic bundle SHA.
                script='from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()'
                kwargs['args']=['-c',script,*kwargs['args'][2:]]
                return actual(**kwargs)
            args=SimpleNamespace(session=fixture.directory,bundle=fixture.bundle,archive=fixture.archive,startup_timeout=5,command="modeling-smoke" if modeling else "animation-smoke" if animation else "bell-smoke" if bell else "authoring-smoke" if authoring else "smoke")
            try:
                with patch.object(mcp,'StdioServerParameters',parameters):
                    if corrupt or bad_property or bad_assignment or bad_uv or bad_key:
                        with self.assertRaises(ExceptionGroup):asyncio.run(desktop.smoke(args))
                    else:
                        result=asyncio.run(desktop.smoke(args))
                        self.assertTrue(result['verified'])
                        if modeling or animation:
                            for flag in (('selection_verified','point_edit_verified','extrusion_verified','triangulation_verified','uv_edit_verified','spline_order_verified') if modeling else ('replacement_verified','move_verified','deletion_verified')):
                                self.assertTrue(result[flag])
                            self.assertTrue(result['native_save_reload_verified'])
                            self.assertFalse(result['undo_redo_verified'])
                        elif bell:
                            self.assertEqual(result['keys'],18);self.assertEqual(len(fixture.tracks),2)
                            self.assertTrue(result['native_save_reload_verified'])
                            self.assertFalse(result['timeline_playback_verified'])
                            self.assertEqual(result['artifact']['sha256'],digest(Path(result['artifact']['path'])))
                            self.assertTrue((fixture.directory/'desktop-artifact.json').is_file())
                            self.assertFalse((fixture.directory/'external-input.c4d').exists())
                        else:self.assertEqual(result['world_position'],[-232.,100.,0.])
                        if authoring:
                            self.assertTrue(result['authoring']['assignment_verified'])
                            self.assertEqual(len(result['authoring']['parameters']),5)
                            self.assertEqual(len(fixture.materials),1)
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive());self.assertIsNone(fixture.error)
                self.assertTrue((fixture.directory/'desktop.closed').is_file())
                self.assertEqual(len(fixture.objects),1 if animation else 1 if bad_uv else 2 if modeling else 7 if bell else 5 if authoring and not bad_property else 2)
                self.assertIn('track_set_key' if animation else 'mesh_uv_write' if modeling else 'save_copy' if bell else 'get_mg',fixture.calls)
            finally:fixture.stop.set();thread.join(timeout=5)

    def test_real_mcp_desktop_modeling_and_terminal_copy(self):self.check_stdio(modeling=True)
    def test_modeling_rejects_bad_native_uv_readback(self):self.check_stdio(modeling=True,bad_uv=True)
    def test_real_mcp_desktop_animation_edits_and_terminal_copy(self):self.check_stdio(animation=True)
    def test_animation_rejects_bad_native_key_receipt(self):self.check_stdio(animation=True,bad_key=True)

    def test_real_mcp_bell_mesh_keys_curves_and_terminal_copy(self):self.check_stdio(bell=True)

    def test_authoring_mcp_edits_properties_creates_material_and_reacquires_tag(self):self.check_stdio(authoring=True)
    def test_authoring_rejects_wrong_native_parameter_readback(self):self.check_stdio(authoring=True,bad_property=True)
    def test_authoring_rejects_wrong_material_assignment(self):self.check_stdio(authoring=True,bad_assignment=True)

    def test_real_mcp_stdio_discovers_creates_batches_and_verifies_scene(self):self.check_stdio()
    def test_real_mcp_smoke_rejects_incorrect_parent_world_transform(self):self.check_stdio(corrupt=True)

if __name__=='__main__':unittest.main()
