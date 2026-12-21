from contextlib import redirect_stdout,contextmanager
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from host.cinema4d import native_mcp as native

class OptionalAcceptanceTests(unittest.TestCase):
    identity=('sdk','host','binary')

    def test_failures_are_reported_and_independent_scenarios_still_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);calls=[]
            managed={'verified':True,'scene':{'path':str(directory/'scene.c4d')}}
            args=SimpleNamespace(rigging_acceptance=True,fields_acceptance=True,render_acceptance=True)
            def run(name):
                def invoke(a,source,identity):
                    calls.append((name,source,identity))
                    if name=='rigging':
                        error=RuntimeError('native typed call rejected: 4')
                        error.native_method='alloc_polygon'
                        error.native_stage='mesh_detached_tags'
                        error.native_transfer={'method':'alloc_polygon','page':2,'pages':2,'sequence':2}
                        raise error
                    return {'edits_verified':True,'fresh_process_reopen_verified':True,'scene_sha256':'a'*64}
                return invoke
            with redirect_stdout(StringIO()):
                result=native.optional_acceptance(args,managed,self.identity,directory,
                    runners={name:run(name) for name in ('rigging','fields','render')})
            self.assertEqual([r[0] for r in calls],['rigging','fields','render'])
            self.assertTrue(all(source==Path(managed['scene']['path']) and identity==self.identity for _,source,identity in calls))
            self.assertFalse(result['verified']);self.assertTrue(result['managed_verified'])
            self.assertEqual(result['scenarios']['rigging'],{'verified':False,'error_type':'RuntimeError','native_status':4,
                'native_method':'alloc_polygon','native_stage':'mesh_detached_tags',
                'native_transfer':{'method':'alloc_polygon','page':2,'pages':2,'sequence':2}})
            self.assertTrue(result['scenarios']['fields']['verified']);self.assertTrue(result['scenarios']['render']['verified'])
            self.assertEqual(json.loads((directory/'optional-acceptance.json').read_text()),result)
            for name in ('rigging','fields','render'):
                self.assertEqual(json.loads((directory/(name+'-acceptance.json')).read_text()),result['scenarios'][name])

    def test_weight_publication_failure_reports_its_native_phase(self):
        with tempfile.TemporaryDirectory() as tmp:
            def fail(*_):
                error=RuntimeError('native typed call rejected: 4')
                error.native_method='set_joint_weight_maps'
                error.native_stage='weight_map_readback'
                raise error
            with redirect_stdout(StringIO()):
                result=native.optional_acceptance(SimpleNamespace(rigging_acceptance=True),
                    {'verified':True,'scene':{'path':'scene.c4d'}}, self.identity,Path(tmp),
                    runners={'rigging':fail})
            self.assertEqual(result['scenarios']['rigging'],
                {'verified':False,'error_type':'RuntimeError','native_method':'set_joint_weight_maps',
                 'native_status':4,'native_stage':'weight_map_readback'})

    def test_reviewed_assertion_labels_keep_runtime_error_category(self):
        from host.cinema4d.acceptance_diagnostics import AcceptanceFailure
        with tempfile.TemporaryDirectory() as tmp:
            def fail(*_):
                raise AcceptanceFailure('rig_tag_search', 'private fixture detail')
            with redirect_stdout(StringIO()):
                result=native.optional_acceptance(SimpleNamespace(rigging_acceptance=True),
                    {'verified':True,'scene':{'path':'scene.c4d'}}, self.identity,Path(tmp),
                    runners={'rigging':fail})
            self.assertEqual(result['scenarios']['rigging'],
                {'verified':False,'error_type':'RuntimeError','acceptance_check':'rig_tag_search'})
            self.assertNotIn('private fixture detail',(Path(tmp)/'rigging-acceptance.json').read_text())

    def test_proofs_required_and_exception_text_is_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            args=SimpleNamespace(rigging_acceptance=True,fields_acceptance=True,render_acceptance=False)
            def private(*_):
                error=ValueError('private SDK declaration or user path')
                error.native_method='private SDK declaration'
                error.native_stage='private SDK declaration'
                error.acceptance_check='private SDK declaration'
                raise error
            output=StringIO()
            with redirect_stdout(output):
                result=native.optional_acceptance(args,{'verified':True,'scene':{'path':'scene.c4d'}},
                    self.identity,Path(tmp),runners={'rigging':lambda *_:{'staged_maps_verified':True},'fields':private})
            self.assertFalse(result['verified'])
            self.assertEqual(result['requested'],['rigging','fields'])
            self.assertNotIn('private SDK',output.getvalue())
            self.assertNotIn('private SDK',(Path(tmp)/'fields-acceptance.json').read_text())
            self.assertFalse((Path(tmp)/'render-acceptance.json').exists())

    def test_skin_requires_deformation_and_reopen_proofs(self):
        for complete,reopened in ((True,True),(False,True),(True,False)):
            with tempfile.TemporaryDirectory() as tmp:
                runner=lambda *_:dict(deformation_verified=complete,fresh_process_reopen_verified=reopened,scene_sha256='a'*64)
                with redirect_stdout(StringIO()):
                    result=native.optional_acceptance(SimpleNamespace(skin_acceptance=True),
                        {'verified':True,'scene':{'path':'source.c4d'}},self.identity,Path(tmp),runners={'skin':runner})
                self.assertEqual(result['verified'],complete and reopened)
                self.assertEqual(result['requested'],['skin'])
                self.assertEqual(json.loads((Path(tmp)/'skin-acceptance.json').read_text()),result['scenarios']['skin'])

    def test_no_requested_scenarios_and_unverified_managed_source(self):
        self.assertIsNone(native.optional_acceptance(SimpleNamespace(),{},self.identity,Path('.'),runners={}))
        with self.assertRaises(ValueError):
            native.optional_acceptance(SimpleNamespace(rigging_acceptance=True),{'verified':False},self.identity,Path('.'),runners={})

    def test_rig_controls_require_evaluation_and_publish_fixed_case_diagnostics(self):
        from host.cinema4d.acceptance_diagnostics import AcceptanceFailure
        with tempfile.TemporaryDirectory() as tmp:
            def failure(*_):
                error=AcceptanceFailure('rig_controls_evaluation','private fixture data');error.acceptance_case='ik';raise error
            for index,(runner,expected) in enumerate(((lambda *_:dict(evaluation_verified=True,fresh_process_reopen_verified=True,scene_sha256='a'*64),True),
                                    (lambda *_:dict(edits_verified=True,fresh_process_reopen_verified=True,scene_sha256='a'*64),False),
                                    (failure,False))):
                directory=Path(tmp)/str(index);directory.mkdir()
                with redirect_stdout(StringIO()):
                    report=native.optional_acceptance(SimpleNamespace(rig_controls_acceptance=True),{'verified':True,'scene':{'path':'input.c4d'}},
                        self.identity,directory,runners={'rig_controls':runner})
                self.assertEqual(report['verified'],expected)
            self.assertEqual(report['scenarios']['rig_controls'],dict(verified=False,error_type='RuntimeError',acceptance_case='ik',acceptance_check='rig_controls_evaluation'))

    def test_selected_scenario_requires_a_persisted_scene_digest(self):
        for digest,verified in (('a'*64,True),('invalid',False)):
            with tempfile.TemporaryDirectory() as tmp:
                args=SimpleNamespace(render_acceptance=True)
                runner=lambda *_:{'edits_verified':True,'fresh_process_reopen_verified':True,'scene_sha256':digest}
                with redirect_stdout(StringIO()):
                    result=native.optional_acceptance(args,{'verified':True,'scene':{'path':'source.c4d'}},
                        self.identity,Path(tmp),runners={'render':runner})
                self.assertEqual(result['verified'],verified)
                self.assertEqual(result['requested'],['render'])

    def test_main_returns_failure_only_after_the_optional_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);identity=self.identity
            worker=SimpleNamespace(execute=lambda *_:None,process=SimpleNamespace(pid=1),directory=directory,
                preview=None,scene={'path':str(directory/'scene.c4d')})
            @contextmanager
            def launch(_):yield worker,None,identity
            argv=['native_mcp','--commandline','Commandline.exe','--module','module','--catalog','catalog',
                  '--archive','sdk.zip','--workspace',str(directory),'--acceptance','--rigging-acceptance']
            with patch.object(sys,'argv',argv),patch.object(native,'launch',launch),\
                 patch.object(native.rpc,'run_exchange',return_value={'verified':True}),\
                 patch.object(native,'optional_acceptance',return_value={'verified':False}) as optional,redirect_stdout(StringIO()):
                with self.assertRaises(SystemExit) as stopped:native.main()
            self.assertEqual(stopped.exception.code,1);optional.assert_called_once()
            baseline=json.loads((directory/'acceptance.json').read_text())
            self.assertTrue(baseline['verified']);self.assertEqual(baseline['acceptance_scope'],'managed')

if __name__=='__main__':unittest.main()
