"""Desktop rig and preview MCP clients against an independent synthetic owner."""
import asyncio
import math
import struct
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from capability_registry.desktop import rows
from host.cinema4d import desktop_mcp as desktop
from host.cinema4d.native_rig_controls_acceptance import PSR_PARAMETERS,IK_PARAMETERS
from host.cinema4d.native_wire import HEADER,RESULT_HEADER,encode_request
from tests.cinema4d.test_desktop_mcp import Fixture


class RigFixture(Fixture):
    def __init__(self,root,fault=None):
        super().__init__(root);self.fault=fault;self.seconds=0.;self.previewed=False
        keys={**PSR_PARAMETERS,**IK_PARAMETERS,'ID_CA_IK_TAG_IKFK':dict(kind='real',value=1.)}
        self.fields={name:str(10000+i)+':'+{'bool':'400006','real':'19','vector':'23','enum_symbol':'15'}[value['kind']]+':0' for i,(name,value) in enumerate(keys.items())}
        self.fields.update({name:str(11000+i)+':133:0' for i,name in enumerate(('ID_CA_IK_TAG_TIP','ID_CA_IK_TAG_TARGET','ID_CA_IK_TAG_POLE'))})
        self.fields.update({'ID_CA_CONSTRAINT_TAG_PSR_ADD':'12000:8:0','ID_CA_CONSTRAINT_TAG_PSR_REMOVE':'12001:8:0'})

    def dispatch(self,raw):
        _,sequence,signature,receiver,_=HEADER.unpack_from(raw)
        method=next(r['method'] for r in rows() if r['id']=='ob:'+signature.hex());values=self.arguments(raw)
        def reply(tag=8,value=None):
            self.calls.append(method)
            payload=b'' if tag==8 else bytes([value]) if tag==5 else struct.pack('<I',value) if tag==6 else struct.pack('<i',value) if tag==1 else struct.pack('<d',value) if tag==2 else struct.pack('<'+str(len(value))+'d',*value) if tag in (3,4) else struct.pack('<H',len(value.encode()))+value.encode()
            return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,0,tag)+payload
        if method=='first_object':return reply(6,next(iter(self.objects),0))
        if method=='insert_tag':
            kind=self.detached[values[0]];result=super().dispatch(raw)
            record=self.tags[self.leases[struct.unpack_from('<I',result,32)[0]]]
            if kind in ('Tcaconstraint','Tcaik'):
                source=PSR_PARAMETERS if kind=='Tcaconstraint' else {**IK_PARAMETERS,'ID_CA_IK_TAG_IKFK':dict(kind='real',value=0.)}
                record['parameters']={self.fields[name]:(False if value['kind']=='bool' else [1.,0.,0.] if value['kind']=='vector' else 0 if value['kind']=='enum_symbol' else .5) for name,value in source.items()}
                record['parameters'].update({'13000:133:0':None} if kind=='Tcaconstraint' else {self.fields[n]:None for n in ('ID_CA_IK_TAG_TIP','ID_CA_IK_TAG_TARGET','ID_CA_IK_TAG_POLE')})
            return result
        if method in ('description_at','parameter_get','parameter_set') and receiver in self.leases and 'parameters' in self.tags[self.leases[receiver]]:
            record=self.tags[self.leases[receiver]];parameters=record['parameters']
            if method=='description_at':
                if type(values[0]) is list:
                    offset,count=values[0][:2];fields=list(parameters)[offset:offset+count];data=[1,0,offset,offset+count if offset+count<len(parameters) else -1,len(fields)]
                    for field in fields:
                        rawpath=field.encode();data.extend([len(rawpath),*rawpath,-1,-1])
                    self.calls.append(method);payload=struct.pack('<I',len(data))+struct.pack('<'+str(len(data))+'i',*data)
                    return RESULT_HEADER.pack(b'OR03',sequence,signature,receiver,0,15)+payload
                return reply(7,self.fields[values[0][6:]]+'|field')
            field=values[0]
            if method=='parameter_set':
                assert values[2]==0 and parameters[field]==values[1]
                parameters[field]=0 if type(values[3]) is str and values[3].startswith('enum:') else values[3]
                if self.fault=='bad_control' and field==self.fields['ID_CA_IK_TAG_IKFK']:parameters[field]=.25
                self.leases.clear();return reply(5,True)
            value=parameters[field]
            if ':133:' in field:return reply(6,value or 0)
            return reply(5,value) if type(value) is bool else reply(1,value) if type(value) is int else reply(3,value) if type(value) is list else reply(2,value)
        if method=='description_at' and values[0]=='ident:ID_BASEOBJECT_REL_POSITION':return reply(7,'910:23:0|Position')
        if method=='cache_message':
            parameters=self.tags[self.leases[receiver]]['parameters']
            assert values[0]=='MSG_DESCRIPTION_COMMAND'
            if values[2]==1:parameters['13001:133:0']=None
            elif values[2]==2:
                parameters.pop('13001:133:0')
                if self.fault=='bad_remove':parameters['13000:133:0']=None
            else:raise AssertionError('unexpected fixture rig action')
            self.leases.clear();return reply(5,True)
        if method=='get_time':return reply(2,self.seconds)
        if method=='set_time':
            self.seconds=values[0];self.previewed=True;self.track_leases.clear();self.leases.clear()
            for record in self.tracks.values():
                axis=int(record['path'].split(':')[-1]);keys=sorted(record['keys'].items());frame=self.seconds*30
                a,b=next((a,b) for a,b in zip(keys,keys[1:]) if a[0]<=frame<=b[0])
                self.objects[record['owner']]['pos'][axis]=a[1]+(b[1]-a[1])*(frame-a[0])/(b[0]-a[0])
            if self.fault!='no_psr':
                record=next(r for r in self.tags.values() if r['kind']=='Tcaconstraint');target=record['parameters']['13000:133:0']
                self.objects[record['owner']]['pos']=self.objects[target]['pos'][:]
            return reply()
        if method=='get_mg' and self.previewed:
            node=self.objects[receiver];name=node['name']
            if name in ('OmniBridge IK Tip','OmniBridge IK Middle'):
                goal=next(r['pos'] for r in self.objects.values() if r['name']=='OmniBridge IK Goal')
                if name.endswith('Tip'):position=[0.,180.,0.] if self.fault=='no_ik' else goal[:]
                else:
                    height=math.sqrt(9000.-sum(v*v for v in goal)/4.);position=[goal[0]/2,goal[1]/2,height]
                    if self.fault=='stretch':position[2]+=10.
                return reply(4,position+[1.,0.,0.,0.,1.,0.,0.,0.,1.])
        return super().dispatch(raw)


class DesktopRigTests(unittest.TestCase):
    def run_client(self,preview=False,fault=None):
        import mcp
        actual=mcp.StdioServerParameters
        with tempfile.TemporaryDirectory() as tmp:
            fixture=RigFixture(tmp,fault);thread=threading.Thread(target=fixture.run);thread.start()
            def parameters(**kwargs):
                kwargs['args']=['-c','from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()',*kwargs['args'][2:]]
                return actual(**kwargs)
            args=SimpleNamespace(session=fixture.directory,bundle=fixture.bundle,archive=fixture.archive,startup_timeout=5,
                                 command='timeline-smoke' if preview else 'rigging-smoke')
            try:
                with patch.object(mcp,'StdioServerParameters',parameters):
                    if fault:
                        with self.assertRaises(ExceptionGroup):asyncio.run(desktop.smoke(args))
                        self.assertNotIn('save_copy',fixture.calls)
                    else:
                        report=asyncio.run(desktop.smoke(args));self.assertTrue(report['verified']);self.assertEqual(report['keys'],9)
                        self.assertEqual(report['solver_evaluation_verified'],preview)
                        self.assertEqual(report['native_save_reload_verified'],not preview)
                        self.assertFalse(report['undo_redo_verified'])
                        if preview:self.assertEqual(report['frames'],[0,12,24]);self.assertFalse(report['continuous_playback_verified'])
                thread.join(timeout=5);self.assertFalse(thread.is_alive());self.assertIsNone(fixture.error)
                self.assertTrue((fixture.directory/'desktop.closed').is_file())
            finally:fixture.stop.set();thread.join(timeout=5)

    def test_rig_authoring_and_native_copy_protocol(self):self.run_client()
    def test_discrete_psr_and_ik_preview_protocol(self):self.run_client(preview=True)
    def test_corrupt_controls_or_removed_survivor_are_rejected(self):
        for fault in ('bad_control','bad_remove'):self.run_client(fault=fault)
    def test_missing_solver_and_stretched_chain_are_rejected(self):
        for fault in ('no_psr','no_ik','stretch'):self.run_client(preview=True,fault=fault)
