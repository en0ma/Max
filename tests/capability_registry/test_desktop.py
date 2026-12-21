import unittest
from pathlib import Path
from capability_registry.desktop import rows,generated_header,MODELING_COMMANDS,DETACHED_COMMANDS
from capability_registry.external import rows as external_rows
from capability_registry.scene_catalog import contracts

class DesktopPolicyTests(unittest.TestCase):
    def test_only_reviewed_canonical_signatures_are_admitted(self):
        selected=rows();external={r['id']:r for r in external_rows()}
        self.assertEqual(len(selected),78)
        self.assertEqual(len({r['id'] for r in selected}),len(selected))
        for row in selected:
            self.assertFalse(row['runtime_enabled'])
            self.assertEqual(row['scope'],'desktop_selected_document')
            if row['method']=='get_mg':
                self.assertEqual(row['id'],next(r for r in contracts() if r['opcode']==39)['id'])
            else:self.assertEqual(row['signature'],external[row['id']]['signature'])
        methods={r['method'] for r in selected}
        self.assertTrue({'alloc_object','insert_object','get_mg','set_pos','description_at','parameter_get','parameter_set','alloc_material','insert_material','alloc_tag','insert_tag','set_texture_material'}<=methods)
        self.assertFalse({'remove_element','evaluate','graph_connect'}&methods)
        self.assertTrue({'set_time','cache_message'}<=methods)

    def test_conversion_policies_reuse_canonical_detached_ownership(self):
        from capability_registry.modeling_commands import COMMANDS
        self.assertEqual(MODELING_COMMANDS,COMMANDS)
        self.assertEqual(set(DETACHED_COMMANDS),{'MCOMMAND_MAKEEDITABLE','MCOMMAND_CURRENTSTATETOOBJECT','MCOMMAND_JOIN','MCOMMAND_SPLIT'})
        self.assertTrue(all(COMMANDS[name]['post']=='detached_polygon' for name in DETACHED_COMMANDS))
        self.assertEqual(len(MODELING_COMMANDS),60)

    def test_checked_in_native_policy_matches_registry(self):
        path=Path(__file__).resolve().parents[2]/'native/cinema4d/module_template/source/omni_generated_desktop.h'
        self.assertEqual(path.read_text(),generated_header())

if __name__=='__main__':unittest.main()
