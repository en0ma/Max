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
        if method=='get_pos' and self.fault=='branch_child_local' and self.state['nodes'][receiver]['name'].endswith(' side child'):return dict(value=[0.,31.,0.])
        if method=='get_pos' and self.fault=='deep_local' and self.state['nodes'][receiver]['name'].endswith(' side grandchild'):return dict(value=[0.,21.,5.])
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
            if self.case in rig.PSR_CASES:parameters.update({'8000:19:0':dict(kind='real',value=1.),'90000:400006:0':dict(kind='bool',value=True)})
            tags[result]=dict(owner=receiver,parameters=parameters,factory=factory[0])
        elif method=='description_at':
            if type(args[0]) is dict:
                parameters=tags[receiver]['parameters'];fields=[p for p in parameters if ':133:' in p]
                if args[0].get('groups'):
                    rows=[]
                    for i,field in enumerate(fields):
                        for p in (field,str(8000+i)+':19:0',str(90000+i)+':400006:0'):
                            rows.append(dict(index=len(rows),path=p,identifier=None,label=None,group=str(30000+i)+':5:0'))
                    rows=rows[args[0]['offset']:args[0]['offset']+args[0]['count']]
                    result=dict(rows=rows,next_offset=args[0]['offset']+len(rows) if args[0]['offset']+len(rows)<3*len(fields) else None)
                else:result=dict(rows=[dict(index=i,path=p,identifier=None,label=None) for i,p in enumerate(fields)],next_offset=None)
            elif args[0][6:] in self.fields:result=dict(path=self.fields[args[0][6:]])
            else:result=dict(path='9000:23:0' if args[0].endswith('POSITION') else '9001:23:0')
        elif method=='parameter_get':result=tags[receiver]['parameters'][args[0]]
        elif method=='cache_message':
            parameters=tags[receiver]['parameters'];count=sum(':133:' in p for p in parameters)
            if args[1]['action']=='constraint_add_target':
                parameters[str(7777+count)+':133:0']=dict(kind='link',value=None)
                parameters[str(8000+count)+':19:0']=dict(kind='real',value=1.)
                parameters[str(90000+count)+':400006:0']=dict(kind='bool',value=True)
            elif args[1]['action']=='constraint_delete_target':
                fields=[p for p in parameters if ':133:' in p]
                prior=[deepcopy([parameters[p],parameters[str(8000+i)+':19:0'],parameters[str(90000+i)+':400006:0']]) for i,p in enumerate(fields)]
                assert [dict(target=r[0]['value'],weight=r[1]['value'],flags=[r[2]['value']]) for r in prior]==args[1]['before']
                selected=args[1]['index'];survivors=[row for i,row in enumerate(prior) if i!=selected]
                if self.fault=='delete_ignored':return dict(value=True)
                if self.fault=='delete_wrong_row':survivors=prior[:-1]
                for i,row in enumerate(survivors):
                    parameters[fields[i]],parameters[str(8000+i)+':19:0'],parameters[str(90000+i)+':400006:0']=row
                for p in (fields[-1],str(7999+count)+':19:0',str(89999+count)+':400006:0'):parameters.pop(p)
                if self.fault=='delete_bad_weight':parameters['8000:19:0']['value']=.5
                if self.fault=='delete_bad_flag':parameters['90000:400006:0']['value']=False
            else:
                assert parameters[str(7776+count)+':133:0']['value'] is None
                for p in (str(7776+count)+':133:0',str(7999+count)+':19:0',str(89999+count)+':400006:0'):parameters.pop(p)
                if self.fault=='remove_changes_survivor':parameters['8000:19:0']['value']=.5
            result=True
        elif method=='parameter_set':
            edit=args[1]['value'];current=tags[receiver]['parameters'][args[0]]
            if args[1]['kind']=='constraint_reorder':
                parameters=tags[receiver]['parameters'];fields=[p for p in parameters if ':133:' in p]
                assert [parameters[p]['value'] for p in fields]==[r['target'] for r in edit['before']]
                for i,row in enumerate(edit['before']):
                    assert row['weight']==parameters[str(8000+i)+':19:0']['value']
                    assert row['flags']==[parameters[str(90000+i)+':400006:0']['value']]
                prior=[deepcopy([parameters[p],parameters[str(8000+i)+':19:0'],parameters[str(90000+i)+':400006:0']]) for i,p in enumerate(fields)]
                for i,j in enumerate(edit['order']):
                    parameters[fields[i]]=prior[j][0]
                    if self.fault!='reorder_links_only':
                        parameters[str(8000+i)+':19:0']=prior[j][1];parameters[str(90000+i)+':400006:0']=prior[j][2]
                if self.fault=='reorder_bad_flag':parameters['90000:400006:0']['value']=False
                return dict(value=True)
            elif args[1]['kind']=='constraint_link_edit':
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
            elif name.endswith(' third goal'):position=[-100.,50.,0.]
            elif name.endswith(' goal'):
                position=[rig.GOAL_X[frame],50. if self.case in rig.PSR_CASES else rig.GOAL_Y[frame],rig.GOAL_Z[frame] if self.case in rig.SPATIAL_CASES else 0.]
                if self.fault=='wrong_goal':position[0]+=10.
            elif self.state['frame']>=0:
                branch=next((b for b in sorted(rig.branch_spec(self.case),key=lambda b:len(b[0]),reverse=True) if name.endswith(b[0])),None)
                if branch:
                    parent=nodes[receiver]['parent'];position=[a+b for a,b in zip(self.call('get_mg',parent)['value'][:3],nodes[receiver]['pos'])]
                    if self.fault=='branch_world' and branch[0]==' side':position[0]+=1.
                    if self.fault=='branch_child_world' and branch[0]==' side child':position[1]+=1.
                    if self.fault=='deep_world' and branch[0]==' side grandchild':position[2]+=1.
                    if self.fault=='elbow_world' and branch[0]==' elbow side':position[0]+=1.
                elif self.case in rig.PSR_CASES:
                    if self.fault!='no_solver':
                        x=rig.GOAL_X[frame]
                        if self.case=='target_editing':x=(x+100.)/2 if self.fault=='ignore_weights' else .25*x+75.
                        elif self.case in rig.DELETE_CASES:x=.25*x-75.
                        elif self.case=='multi_constraint' and self.fault!='single_target':x=(x+100.)/2
                        position=[x,50.,0.]
                elif self.case=='ik_long' and any(name.endswith(s) for s,_ in rig.chain_spec(self.case)):
                    index=next(i for i,(s,_) in enumerate(rig.chain_spec(self.case),1) if name.endswith(s))
                    end=self.endpoint(frame);length=math.sqrt(sum(v*v for v in end));axis=[v/length for v in end]
                    norm=math.hypot(end[1],end[2]);perpendicular=[0.,-end[2]/norm,end[1]/norm]
                    step=(length-40.)/4.;height=math.sqrt(2500.-step*step)
                    position=end if index==5 else [a*step*index+(height*p if index%2 else 0.) for a,p in zip(axis,perpendicular)]
                    if self.fault=='long_stretch' and index==3:position[1]+=10.
                    if self.fault=='no_solver':position=[sum(v[j] for _,v in rig.chain_spec(self.case)[:index]) for j in range(3)]
                elif name.endswith(' middle'):
                    if self.case in ('ik',*rig.SPATIAL_CASES,*rig.BLENDS):
                        end=self.endpoint(frame)
                        y,z=end[1:];norm=math.hypot(y,z);height=math.sqrt(9000.-sum(v*v for v in end)/4.)
                        position=[end[0]/2,end[1]/2-height*z/norm,end[2]/2+height*y/norm]
                    else:
                        angle=rig.FK_ANGLES[frame];position=[30.*math.cos(angle)+90.*math.sin(angle),90.*math.cos(angle)-30.*math.sin(angle),0.]
                    if self.fault=='stretch':position[2]+=10.
                elif name.endswith(' tip'):
                    if self.case in ('ik',*rig.SPATIAL_CASES,*rig.BLENDS) and self.fault!='no_solver' or self.case=='fk' and self.fault=='ik_in_fk':
                        position=self.endpoint(frame)
                    elif self.case=='fk':
                        angle=rig.FK_ANGLES[frame];position=[180.*math.sin(angle),180.*math.cos(angle),0.]
                    else:position=[0.,180.,0.]
                elif not name.endswith(' pole'):
                    position=[100.,0.,0.] if self.fault=='root_motion' else [0.,0.,0.]
            result=position+[1.,0.,0.,0.,1.,0.,0.,0.,1.]
        return dict(value=deepcopy(result))

    def endpoint(self,frame):
        end=[rig.GOAL_X[frame],rig.GOAL_Y[frame],rig.GOAL_Z[frame] if self.case in rig.SPATIAL_CASES else 0.]
        if self.case in rig.BLENDS:
            angle=rig.FK_ANGLES[frame];fk=[180.*math.sin(angle),180.*math.cos(angle),0.]
            if self.fault=='blend_is_fk':return fk
            if self.fault=='blend_is_ik':return end
            ratio=.5 if self.fault=='stuck_blend' else rig.BLENDS[self.case]
            return [a*(1-ratio)+b*ratio for a,b in zip(fk,end)]
        return end


class RigControlTests(unittest.TestCase):
    identity=('sdk','host','binary')
    def run_case(self,case,fault=None,blend_poses=None):
        saved=None;sessions=[]
        @contextmanager
        def start(_):
            nonlocal saved
            author_fault=fault in ('remove_changes_survivor','reorder_links_only','reorder_bad_flag')
            fixture=RigFixture(case,saved,fault if sessions or author_fault else None);sessions.append(fixture)
            if fault=='reopen_value' and len(sessions)==2:
                next(iter(fixture.state['tags'].values()))['parameters'][fixture.fields['ID_CA_IK_TAG_STRENGTH']]=dict(kind='real',value=.25)
            yield fixture,None,self.identity
            if fixture.saved is not None:saved=fixture.saved
        with patch.object(rig,'bind',lambda worker,*_:(worker.call,worker.doc)):
            result=rig.run_case(SimpleNamespace(),Path('source.c4d'),self.identity,case,start=start,blend_poses=blend_poses)
        return result,sessions

    def test_distinct_blends_across_reopened_scenes(self):
        poses={}
        for case,ratio in rig.BLENDS.items():
            result,_=self.run_case(case,blend_poses=poses)
            self.assertEqual(result['blend'],ratio)
            self.assertEqual(len(poses[case]),2)
        with self.assertRaises(AcceptanceFailure):
            self.run_case('blend_quarter','stuck_blend',{'blend':poses['blend']})

    def test_constraint_ik_fk_author_save_and_independent_reopen_evaluation(self):
        for case in rig.CASES:
            with self.subTest(case=case):
                result,sessions=self.run_case(case)
                self.assertTrue(result['evaluation_verified']);self.assertEqual(len(sessions),4 if case in rig.DELETE_CASES else 3)
                self.assertEqual(result['evaluation_processes'],2)
                if case=='ik_long':self.assertEqual(result['chain_joints'],6)
                if case=='ik_deep_branch':self.assertEqual(result['side_joints'],6)
                self.assertEqual(sum(m=='evaluate' for s in sessions for m,_,_ in s.calls),6)
                self.assertFalse(any(m in ('parameter_set','set_pos','track_add_key','save_copy','cache_message') for s in sessions[-2:] for m,_,_ in s.calls))
                if case in rig.DELETE_CASES:
                    self.assertTrue(result['deletion_after_reopen']);self.assertEqual(result['targets_remaining'],2)
                    self.assertTrue(any(m=='cache_message' and a[1]['action']=='constraint_delete_target' for m,_,a in sessions[1].calls))

    def test_absent_solver_stretch_goal_drift_fk_leak_and_reopen_corruption_fail(self):
        cases=(('constraint','no_solver'),('ik','no_solver'),('ik','stretch'),('ik','root_motion'),
               ('ik','wrong_goal'),('fk','ik_in_fk'),('ik','reopen_value'),('multi_constraint','single_target'),
               ('blend','blend_is_fk'),('blend','blend_is_ik'),('ik3d','no_solver'),('ik_branch','branch_local'),('ik_branch','branch_world'),
               ('ik_branch','branch_child_local'),('ik_branch','branch_child_world'),('target_editing','ignore_weights'),
               ('target_editing','remove_changes_survivor'),('target_editing','reorder_links_only'),('target_editing','reorder_bad_flag'),
               ('target_empty','delete_wrong_row'),('target_duplicate','delete_bad_weight'),('target_delete','delete_ignored'),('target_delete','delete_wrong_row'),('target_delete','delete_bad_weight'),('target_delete','delete_bad_flag'),
               ('ik_long','no_solver'),('ik_long','long_stretch'),('ik_deep_branch','deep_local'),('ik_deep_branch','deep_world'),('ik_deep_branch','elbow_world'))
        for case,fault in cases:
            with self.subTest(case=case,fault=fault),self.assertRaises(AcceptanceFailure):self.run_case(case,fault)

    def test_deleting_first_or_last_row_preserves_survivor_payload_order(self):
        for index in (0,2):
            fixture=RigFixture('target_delete');name='boundary target deletion'
            rig.author(fixture.call,fixture.doc,name,'target_delete')
            owner=rig.find_named(fixture.call,fixture.doc,name);before=rig.target_rows(fixture.call,owner)
            rig.delete_target(fixture.call,owner,index)
            self.assertEqual(rig.target_prior(rig.target_rows(fixture.call,owner)),rig.target_prior([row for i,row in enumerate(before) if i!=index]))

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
        request['arguments'][1]['action']='constraint_remove_target'
        session.invoke(ident,request);self.assertFalse(session.cache_changed)
        self.assertEqual(calls[-1],['MSG_DESCRIPTION_COMMAND','123:8:0',2])
        for action in ('arbitrary_button','delete_any_target'):
            request['arguments'][1]['action']=action
            with self.assertRaises(ValueError):session.prepare(ident,request)

    def test_reordering_requires_complete_scoped_distinct_prior_and_a_permutation(self):
        from host.cinema4d.native_wire import ResourceArrayArgument,IndexBufferArgument,RealBufferArgument
        calls=[];worker=SimpleNamespace(namespace='b'*32,sequence=0)
        def exchange(ident,receiver,args):
            encode_request(1,ident,receiver,args);calls.append(args);return 'verified',[True]
        worker.exchange_contextual=exchange;session=ExternalSession(worker)
        ident=next(i for i,r in session.rows.items() if r['method']=='parameter_set')
        prior=[dict(target=worker.namespace+':e1',weight=.25,flags=[True]),dict(target=worker.namespace+':e2',weight=.75,flags=[False])]
        def request(before,order):return dict(receiver_id=worker.namespace+':t536870913',arguments=['7777:133:0',dict(kind='constraint_reorder',value=dict(before=before,order=order)),0])
        session.invoke(ident,request(prior,[1,0]))
        self.assertEqual(calls[-1],['7777:133:0',ResourceArrayArgument((1,2)),0,IndexBufferArgument((1,0)),RealBufferArgument((.25,1.,.75,0.))])
        for before,order in ((prior,[0,1]),(prior,[1,1]),(prior,[True,0]),(prior,[2,0]),([prior[0],None],[1,0]),([prior[0]]*2,[1,0]),
                             ([prior[0],{**prior[1],'target':'a'*32+':e2'}],[1,0]),([prior[0],{**prior[1],'weight':float('nan')}],[1,0]),
                             ([prior[0],{**prior[1],'flags':[1]}],[1,0])):
            with self.assertRaises(ValueError):session.prepare(ident,request(before,order))

