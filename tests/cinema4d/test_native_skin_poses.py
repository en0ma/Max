"""Analytic doubles exercise acceptance checks, not licensed SDK behavior."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import math
import unittest
from unittest.mock import patch
from tests.cinema4d.test_native_skin_acceptance import SkinFixture
from host.cinema4d import native_skin_acceptance as skin, native_skin_poses as poses


class PoseFixture(SkinFixture):
    def __init__(self, case, state=None, fault=None):
        super().__init__(state);self.case=case;self.pose_fault=fault

    def call(self, method, receiver, *args):
        handled=('description_at','parameter_set','parameter_get','insert_track','get_mg','get_rot','get_scale','deform_cache_points')
        if method not in handled:return super().call(method,receiver,*args)
        self.binding.prepare(self.ids[method],dict(receiver_id=receiver,arguments=list(args)))
        self.worker.sequence+=1;self.calls.append((method,receiver,args))
        nodes=self.state['nodes'];frame=max(self.state['frame'],0)
        if method=='description_at':
            parameters=[*skin.SKIN_SETTINGS,'ID_BASEOBJECT_REL_ROTATION','ID_BASEOBJECT_REL_SCALE']
            result=dict(path=str(2000+parameters.index(args[0][6:]))+':15:0')
        elif method=='parameter_set':
            nodes[receiver].setdefault('parameters',{})[args[0]]=dict(kind='int32',value=0);result=True
        elif method=='parameter_get':result=nodes[receiver]['parameters'][args[0]]
        elif method=='insert_track':
            self.state['owned'].pop(args[0]);result=self.namespace+':a'+str(872415233+len(self.state['tracks']))
            self.state['tracks'][result]=dict(owner=receiver,keys=[])
        elif method in ('get_rot','get_scale'):
            result=[0.,0.,0.] if method=='get_rot' else [1.,1.,1.]
            if self.pose_fault!='ignored_animation':
                index=0 if nodes[receiver]['name'].endswith('joint 0') else 1
                _,parameter,axis,motion=poses.ANIMATIONS[self.case][index]
                if (method=='get_rot')==parameter.endswith('ROTATION'):result['xyz'.index(axis)]=motion[frame]
        elif method=='get_mg':
            result=skin.IDENTITY[:]
            if nodes[receiver]['type']=='Ojoint':
                child=nodes[receiver]['name'].endswith('joint 1')
                if child:result[1]=100.
                if self.case=='rotation_blend':
                    if frame==1:
                        result[3:9]=[0.,-1.,0.,1.,0.,0.]
                        if child:result[:3]=[100.,0.,0.]
                    elif frame==2 and child and self.pose_fault!='ignored_child_matrix':result[3:9]=[0.,1.,0.,-1.,0.,0.]
                else:
                    result[3]=(1.,1.5,.75)[frame]
                    if child and self.pose_fault!='ignored_child_matrix':result[7]=(1.,.5,2.)[frame]
            elif self.pose_fault=='whole_mesh':result[0]=float(frame)
        else:
            if type(args[1]) is dict:return dict(value=dict(frame=frame,fps=30,count=2,offset=0,point_count=6,faces=skin.FACES[:]))
            points=skin.POINTS[:]
            for p in range(0 if self.pose_fault=='control' else 1,6):
                x,y,z=skin.POINTS[3*p:3*p+3]
                if self.case=='rotation_blend':
                    root=(y,-x,z) if frame==1 else (x,y,z)
                    child=(100.-y,100.+x,z) if frame==2 else root
                else:
                    root=(x*(1.,1.5,.75)[frame],y,z)
                    child=(root[0],100.+(y-100.)*(1.,.5,2.)[frame],z)
                if self.pose_fault=='rigid_only':child=root
                a=poses.MAPS[0][p] if p else .5;b=1.-a
                points[3*p:3*p+3]=[a*root[r]+b*child[r] for r in range(3)]
            if self.pose_fault=='undeformed':points=skin.POINTS[:]
            if self.pose_fault=='nan':points[4]=float('nan')
            result=dict(frame=frame+int(self.pose_fault=='stale_frame'),fps=30,count=6,offset=0,points=points)
        return dict(value=deepcopy(result))


class PoseTests(unittest.TestCase):
    identity=('sdk','host','binary')
    def run_case(self,case,fault=None):
        sessions=[];saved=None
        @contextmanager
        def start(_):
            nonlocal saved
            fixture=PoseFixture(case,saved,fault if sessions else None);sessions.append(fixture)
            yield fixture,None,self.identity
            if fixture.saved is not None:saved=fixture.saved
        with patch.object(poses,'bind',lambda worker,*_:(worker.call,worker.doc)):
            result=poses.run_pose(SimpleNamespace(),Path('input.c4d'),self.identity,case,start=start)
        return result,sessions

    def test_independent_rotations_blended_weights_and_nonuniform_scales(self):
        for case in poses.ANIMATIONS:
            with self.subTest(case=case):
                result,sessions=self.run_case(case)
                self.assertTrue(result['deformation_verified']);self.assertEqual(result['animated_joints'],2)
                self.assertEqual(len(sessions),3)
                self.assertEqual(sum(m=='evaluate' for s in sessions for m,_,_ in s.calls),6)
                self.assertEqual(sum(m=='parameter_set' for s in sessions for m,_,_ in s.calls),4)
                self.assertFalse(any(m in ('set_pos','set_rot','set_scale','parameter_set') for s in sessions[1:] for m,_,_ in s.calls))

    def test_missing_child_motion_and_cache_false_positives_are_rejected(self):
        for case in poses.ANIMATIONS:
            for fault in ('ignored_child_matrix','ignored_animation','undeformed','control','whole_mesh','stale_frame','nan'):
                with self.subTest(case=case,fault=fault),self.assertRaises(skin.AcceptanceFailure):self.run_case(case,fault)
        with self.assertRaises(skin.AcceptanceFailure):self.run_case('rotation_blend','rigid_only')

    def test_all_cases_are_required_and_failure_identifies_the_case(self):
        proof=dict(deformation_verified=True,fresh_process_reopen_verified=True,scene_sha256='a'*64)
        with patch.object(skin,'run_translation',return_value=proof),patch.object(poses,'run_pose',return_value=proof) as run:
            result=skin.run_skin(SimpleNamespace(),Path('input.c4d'),self.identity)
            self.assertEqual(set(result['cases']),{'translation','rotation_blend','scale_blend'});self.assertEqual(run.call_count,2)
        with patch.object(skin,'run_translation',return_value=proof),patch.object(poses,'run_pose',side_effect=skin.AcceptanceFailure('skin_joint_pose','test')):
            with self.assertRaises(skin.AcceptanceFailure) as stopped:skin.run_skin(SimpleNamespace(),Path('input.c4d'),self.identity)
            self.assertEqual(stopped.exception.acceptance_case,'rotation_blend')
