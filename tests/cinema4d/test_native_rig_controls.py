"""Typed rig-control and orchestration doubles; no licensed SDK execution."""
from contextlib import contextmanager
from copy import deepcopy
import math
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tests.cinema4d.test_native_skin_acceptance import SkinFixture
from host.cinema4d import native_rig_controls_acceptance as rig
from host.cinema4d.acceptance_diagnostics import AcceptanceFailure
from host.cinema4d.external_session import ExternalSession
from host.cinema4d.native_wire import encode_request


class RigFixture(SkinFixture):
    def __init__(self,case,state=None,fault=None):
        super().__init__(state);self.case=case;self.fault=fault
        self.links=('ID_CA_IK_TAG_TIP','ID_CA_IK_TAG_TARGET','ID_CA_IK_TAG_POLE')
        self.fields={identifier:str(1000+i)+':15:0' for i,identifier in enumerate((*rig.PSR_PARAMETERS,*rig.IK_PARAMETERS,'ID_CA_IK_TAG_IKFK',*self.links))}
        self.fields.update({identifier:str(2000+i)+':133:0' for i,identifier in enumerate(self.links)})

    def call(self,method,receiver,*args):
        special=('insert_tag','description_at','parameter_set','parameter_get','insert_track','first_track','next_track','track_description','get_mg','get_rot','get_scale','cache_message')
        if method=='get_pos' and self.fault=='branch_local' and self.state['nodes'][receiver]['name'].endswith(' side'):return dict(value=[61.,0.,0.])
        if method not in special:return super().call(method,receiver,*args)
        self.binding.prepare(self.ids[method],dict(receiver_id=receiver,arguments=list(args)))
        self.worker.sequence+=1;self.calls.append((method,receiver,args))
        nodes=self.state['nodes'];tags=self.state['tags'];tracks=self.state['tracks'];frame=max(0,self.state['frame'])
        if method=='insert_tag':
            _,factory=self.state['owned'].pop(args[0]);result=self.namespace+':t536870913'
            values={key:deepcopy(value) for key,value in (rig.PSR_PARAMETERS if self.case in rig.PSR_CASES else rig.IK_PARAMETERS).items()}
            for item in values.values():
                if item['kind']=='bool':item['value']=not item['value']
                elif item['kind']=='real':item['value']=.5
                elif item['kind']=='vector':item['value']=[5.,0.,0.]
                elif item['kind']=='enum_symbol':item.update(kind='int32',value=1)
            if self.case in rig.PSR_CASES:values['target']=dict(kind='link',value=None)
            else:
                values.update({key:dict(kind='link',value=None) for key in self.links})
                values['ID_CA_IK_TAG_IKFK']=dict(kind='real',value=.5)
            parameters={('7777:133:0' if key=='target' else self.fields[key]):item for key,item in values.items()}
            tags[result]=dict(owner=receiver,parameters=parameters,factory=factory[0])
        elif method=='description_at':
            if type(args[0]) is dict:
                fields=[p for p in tags[receiver]['parameters'] if ':133:' in p]
                result=dict(rows=[dict(index=i,path=p,identifier=None,label=None) for i,p in enumerate(fields)],next_offset=None)
            elif args[0][6:] in self.fields:result=dict(path=self.fields[args[0][6:]])
            else:result=dict(path='9000:23:0' if args[0].endswith('POSITION') else '9001:23:0')
        elif method=='parameter_get':result=tags[receiver]['parameters'][args[0]]
        elif method=='cache_message':
            assert args[1]['action']=='constraint_add_target'
            tags[receiver]['parameters']['7778:133:0']=dict(kind='link',value=None);result=True
        elif method=='parameter_set':
            edit=args[1]['value'];current=tags[receiver]['parameters'][args[0]]
            if args[1]['kind']=='constraint_link_edit':
                assert current['value']==edit['before'];result=dict(kind='link',value=edit['after'])
            else:
                assert current==edit['before'];result=deepcopy(edit['after'])
                if result['kind']=='enum_symbol':result=dict(kind='int32',value=int(result['value'].endswith('_3D')))
            tags[receiver]['parameters'][args[0]]=result;result=True
        elif method=='insert_track':
            _,values=self.state['owned'].pop(args[0]);result=self.namespace+':a'+str(872415233+len(tracks))
            descriptor=values[0];description=descriptor['path']+'/'+str(1000+'xyz'.index(descriptor['component']))+':19:0'
            tracks[result]=dict(owner=receiver,description=description,keys=[])
        elif method=='track_description':result=tracks[receiver]['description']
        elif method in ('first_track','next_track'):
            owner=receiver if method=='first_track' else tracks[receiver]['owner']
            siblings=[i for i,t in tracks.items() if t['owner']==owner]
            index=0 if method=='first_track' else siblings.index(receiver)+1
            result=siblings[index] if index<len(siblings) else None
        elif method in ('get_rot','get_scale'):result=[0.,0.,0.] if method=='get_rot' else [1.,1.,1.]
        else:
            name=nodes[receiver]['name'];position=nodes[receiver]['pos'][:]
            if name.endswith(' second goal'):position=[100.,50.,0.]
            elif name.endswith(' goal'):
                position=[rig.GOAL_X[frame],50. if self.case in rig.PSR_CASES else rig.GOAL_Y[frame],rig.GOAL_Z[frame] if self.case in rig.SPATIAL_CASES else 0.]
                if self.fault=='wrong_goal':position[0]+=10.
            elif self.state['frame']>=0:
                if self.case in rig.PSR_CASES:
                    if self.fault!='no_solver':position=[(rig.GOAL_X[frame]+100.)/2 if self.case=='multi_constraint' and self.fault!='single_target' else rig.GOAL_X[frame],50.,0.]
                elif name.endswith(' middle'):
                    if self.case in ('ik',*rig.SPATIAL_CASES,'blend'):
                        end=self.endpoint(frame)
                        y,z=end[1:];norm=math.hypot(y,z);height=math.sqrt(9000.-sum(v*v for v in end)/4.)
                        position=[end[0]/2,end[1]/2-height*z/norm,end[2]/2+height*y/norm]
                    else:
                        angle=rig.FK_ANGLES[frame];position=[30.*math.cos(angle)+90.*math.sin(angle),90.*math.cos(angle)-30.*math.sin(angle),0.]
                    if self.fault=='stretch':position[2]+=10.
                elif name.endswith(' tip'):
                    if self.case in ('ik',*rig.SPATIAL_CASES,'blend') and self.fault!='no_solver' or self.case=='fk' and self.fault=='ik_in_fk':
                        position=self.endpoint(frame)
                    elif self.case=='fk':
                        angle=rig.FK_ANGLES[frame];position=[180.*math.sin(angle),180.*math.cos(angle),0.]
                    else:position=[0.,180.,0.]
                elif name.endswith(' side'):position=[61. if self.fault=='branch_world' else 60.,0.,0.]
                elif not name.endswith(' pole'):
                    position=[100.,0.,0.] if self.fault=='root_motion' else [0.,0.,0.]
            result=position+[1.,0.,0.,0.,1.,0.,0.,0.,1.]
        return dict(value=deepcopy(result))

    def endpoint(self,frame):
        end=[rig.GOAL_X[frame],rig.GOAL_Y[frame],rig.GOAL_Z[frame] if self.case in rig.SPATIAL_CASES else 0.]
        if self.case=='blend':
            angle=rig.FK_ANGLES[frame];fk=[180.*math.sin(angle),180.*math.cos(angle),0.]
            if self.fault=='blend_is_fk':return fk
            if self.fault=='blend_is_ik':return end
            return [(a+b)/2 for a,b in zip(fk,end)]
        return end


class RigControlTests(unittest.TestCase):
    identity=('sdk','host','binary')
    def run_case(self,case,fault=None):
        saved=None;sessions=[]
        @contextmanager
        def start(_):
            nonlocal saved
            fixture=RigFixture(case,saved,fault if sessions else None);sessions.append(fixture)
            if fault=='reopen_value' and len(sessions)==2:
                next(iter(fixture.state['tags'].values()))['parameters'][fixture.fields['ID_CA_IK_TAG_STRENGTH']]=dict(kind='real',value=.25)
            yield fixture,None,self.identity
            if fixture.saved is not None:saved=fixture.saved
        with patch.object(rig,'bind',lambda worker,*_:(worker.call,worker.doc)):
            result=rig.run_case(SimpleNamespace(),Path('source.c4d'),self.identity,case,start=start)
        return result,sessions

    def test_constraint_ik_fk_author_save_and_independent_reopen_evaluation(self):
        for case in rig.CASES:
            with self.subTest(case=case):
                result,sessions=self.run_case(case)
                self.assertTrue(result['evaluation_verified']);self.assertEqual(len(sessions),3)
                self.assertEqual(sum(m=='evaluate' for s in sessions for m,_,_ in s.calls),6)
                self.assertFalse(any(m in ('parameter_set','set_pos','track_add_key','save_copy') for s in sessions[1:] for m,_,_ in s.calls))

    def test_absent_solver_stretch_goal_drift_fk_leak_and_reopen_corruption_fail(self):
        cases=(('constraint','no_solver'),('ik','no_solver'),('ik','stretch'),('ik','root_motion'),
               ('ik','wrong_goal'),('fk','ik_in_fk'),('ik','reopen_value'),('multi_constraint','single_target'),
               ('blend','blend_is_fk'),('blend','blend_is_ik'),('ik3d','no_solver'),('ik_branch','branch_local'),('ik_branch','branch_world'))
        for case,fault in cases:
            with self.subTest(case=case,fault=fault),self.assertRaises(AcceptanceFailure):self.run_case(case,fault)

    def test_guarded_tag_scalar_wire_and_input_rejections(self):
        calls=[];worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args);calls.append(args);return 'verified',[True]
        worker.exchange_contextual=exchange;session=ExternalSession(worker)
        ident=next(i for i,r in session.rows.items() if r['method']=='parameter_set')
        tag=worker.namespace+':t536870913'
        def request(before,after,receiver=tag):return dict(receiver_id=receiver,arguments=['1000:400006:0',dict(kind='tag_parameter_edit',value=dict(before=before,after=after)),0])
        before=dict(kind='bool',value=False);after=dict(kind='bool',value=True)
        session.invoke(ident,request(before,after));self.assertEqual(calls[-1][1:],[False,0,True])
        for item in (request(before,before),request(before,dict(kind='real',value=1.)),request(before,after,worker.namespace+':e1'),
                     request(dict(kind='int32',value=0),dict(kind='enum_symbol',value='UNKNOWN'))):
            with self.assertRaises(ValueError):session.prepare(ident,item)
        session.invoke(ident,request(dict(kind='int32',value=1),dict(kind='enum_symbol',value='ID_CA_IK_TAG_SOLVER_2D')))
        self.assertEqual(calls[-1][1:],[1,0,'enum:ID_CA_IK_TAG_SOLVER_2D'])

    def test_target_add_message_keeps_authored_state_and_rejects_unknown_actions(self):
        calls=[];worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args);calls.append(args);return 'verified',[True]
        worker.exchange_contextual=exchange;session=ExternalSession(worker)
        ident=next(i for i,r in session.rows.items() if r['method']=='cache_message')
        request=dict(receiver_id=worker.namespace+':t536870913',arguments=['MSG_DESCRIPTION_COMMAND',dict(action='constraint_add_target',path='123:8:0')])
        result=session.invoke(ident,request)
        self.assertTrue(result['result']['value']);self.assertFalse(session.cache_changed)
        self.assertEqual(calls[-1],['MSG_DESCRIPTION_COMMAND','123:8:0',1])
        for action in ('arbitrary_button','constraint_remove_target'):
            request['arguments'][1]['action']=action
            with self.assertRaises(ValueError):session.prepare(ident,request)
